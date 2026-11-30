"""Lane C — booking routes (Pass 1 sketch, 2026-11-27).

Endpoints (build-plan rows 3, 4, 8):
- POST /api/slots/check      {record_id, date, timeZone, eventTypeId}
                              -> {slots:[UTC ISO...]} — only these may be booked
- POST /api/bookings/confirm  {record_id, start_utc, attendee{...},
                              confirm: CONFIRM|CANCEL, consent}
                              -> requires consent=true + CONFIRM + verified
                              (browsed) slot; 409 -> nearest-3 re-offer
- GET  /api/records/{id}      operator Bearer -> full record; OTP/Aadhaar
                              redacted as [REDACTED]

Frozen rules enforced server-side (freeze §5, §3, §1):
- slots-first: confirm with an unbrowsed start_utc -> 400 (never silent book)
- idempotency: UNIQUE(phone_e164, slot_utc, event_type_id) -> existing ref
- consent gate: consent falsy or confirm != CONFIRM -> 400/403, no booking
- status vocab: confirming -> booked -> sms_sent | needs_sms_retry | cancelled

Lane A/B: persistence (models) + audit logger are owned by lanes A/B.
This file mirrors every write into services.booking's in-memory store so the
MOCK_MODE round-trip works before/without the DB, and prefers Lane A models
only when importable. Lane files are never created here.
"""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

from app.services import booking as booking_svc
from app.services import sms as sms_svc

router = APIRouter(tags=["booking"])

CONSENT_TRUE = {"true", "yes", "y", "haan", "hanji", "1"}
CONFIRM_WORD = "CONFIRM"

# OTP/Aadhaar-shaped spans get redacted in the operator view (row 8).
_REDACT_PATTERNS = [
    re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b"),          # Aadhaar-like 12 digits
    re.compile(r"(?i)\b(?:otp|one[- ]time)[\s:]*\d{3,8}\b"),
    re.compile(r"\b\d{4,8}\b(?=.*otp)", re.IGNORECASE),
]


def _redact(text: Optional[str]) -> Optional[str]:
    if not text:
        return text
    out = str(text)
    for pat in _REDACT_PATTERNS:
        out = pat.sub("[REDACTED]", out)
    return out


def is_mock() -> bool:
    # Lane A owns MOCK_MODE (app/config.py computes True when keys absent);
    # raw getenv alone is empty in compose, so consult config first.
    try:
        from app import config as _cfg

        if bool(getattr(_cfg, "MOCK_MODE", False)):
            return True
    except Exception:
        pass
    return os.getenv("MOCK_MODE", "").strip().lower() in ("1", "true", "yes")


def _operator_token() -> Optional[str]:
    return os.getenv("OPERATOR_TOKEN") or None


def _check_operator(authorization: Optional[str]) -> None:
    """Row 8 auth. Mock accepts `Bearer test-token` (freeze §2)."""
    if is_mock() and (authorization or "").strip() == "Bearer test-token":
        return
    expected = _operator_token()
    if expected and (authorization or "").strip() == f"Bearer {expected}":
        return
    raise HTTPException(status_code=401, detail="operator auth required")


def _audit(event: str, record_id: str, **fields: Any) -> None:
    """Best-effort Lane B audit log (guarded: never breaks the request)."""
    try:
        from app.guardrails import audit as audit_mod  # type: ignore
        log = getattr(audit_mod, "log_event", None) or getattr(
            audit_mod, "log", None)
        if callable(log):
            try:
                log(record_id=record_id, event=event, **fields)
            except TypeError:
                log({"record_id": record_id, "event": event, **fields})
    except Exception:
        pass


def _consent_given(value: Any) -> bool:
    if value is True:
        return True
    if value is False or value is None:
        return False
    return str(value).strip().lower() in CONSENT_TRUE


# --------------------------------------------------------------------------
# Schemas
# --------------------------------------------------------------------------
class SlotsCheckIn(BaseModel):
    record_id: str
    date: Optional[str] = None
    timeZone: str = "Asia/Kolkata"
    eventTypeId: Optional[int] = None


class Attendee(BaseModel):
    name: Optional[str] = None
    phoneNumber: Optional[str] = None
    timeZone: str = "Asia/Kolkata"
    language: str = "hi"
    email: Optional[str] = None


class BookingConfirmIn(BaseModel):
    record_id: str
    start_utc: str
    attendee: Attendee = Field(default_factory=Attendee)
    confirm: str = "CONFIRM"
    consent: Any = False
    eventTypeId: Optional[int] = None


# --------------------------------------------------------------------------
# POST /api/slots/check (build-plan row 3)
# --------------------------------------------------------------------------
@router.post("/api/slots/check")
def slots_check(body: SlotsCheckIn) -> Dict[str, Any]:
    result = booking_svc.get_slots(
        record_id=body.record_id, date=body.date,
        time_zone=body.timeZone or "Asia/Kolkata",
        event_type_id=body.eventTypeId)
    # Register booking_ref at browse time (deterministic from record_id) so
    # track/:ref resolves from slots_check onward, not just after confirm.
    booking_svc.upsert_record(
        body.record_id, status="confirming",
        booking_ref=booking_svc.booking_ref_for(body.record_id))
    _audit("slots_check", body.record_id, count=result.get("count"),
           mock=result.get("mock"))
    return result


# --------------------------------------------------------------------------
# POST /api/bookings/confirm (build-plan row 4)
# --------------------------------------------------------------------------
@router.post("/api/bookings/confirm")
def bookings_confirm(body: BookingConfirmIn) -> Dict[str, Any]:
    word = str(body.confirm or "").strip().upper()

    if word == "CANCEL":
        booking_svc.upsert_record(body.record_id, status="cancelled")
        _audit("booking_cancel", body.record_id)
        return {"ok": True, "status": "cancelled",
                "record_id": body.record_id}

    # Consent gate: requires consent=true (YES|HAAN per row 4) + CONFIRM.
    if not _consent_given(body.consent):
        raise HTTPException(status_code=403,
                            detail="consent required (consent=true)")
    if word != CONFIRM_WORD:
        raise HTTPException(status_code=400,
                            detail="confirm must be CONFIRM (or CANCEL)")

    slot = booking_svc.normalize_slot_utc(body.start_utc)
    if not slot:
        raise HTTPException(status_code=400, detail="bad start_utc")
    if not booking_svc.is_browsed(body.record_id, slot):
        # Freeze §5: 400 on unbrowsed start — slots-first enforced server-side.
        raise HTTPException(
            status_code=400,
            detail={"error": "slot_not_browsed",
                    "message": "start_utc was not returned by slots/check; "
                               "browse slots first",
                    "nearest": booking_svc.nearest_slots(
                        slot, booking_svc.seed_slots(body.eventTypeId))})

    attendee = body.attendee.model_dump()
    created = booking_svc.create_booking(
        record_id=body.record_id, start_utc=slot, attendee=attendee,
        event_type_id=body.eventTypeId,
        phone_raw=attendee.get("phoneNumber"),
        name=attendee.get("name"),
        language=attendee.get("language") or "hi")

    if not created.get("ok"):
        if created.get("error") == "slot_taken":
            # 409 upstream -> nearest-3 re-offer (freeze §5), HTTP 409.
            raise HTTPException(status_code=409, detail={
                "error": "slot_taken", "nearest": created.get("nearest", [])})
        if created.get("error") == "bad_phone":
            raise HTTPException(status_code=400, detail="bad phoneNumber")
        raise HTTPException(status_code=502,
                            detail=created.get("error") or "booking failed")

    # DONE -> booked, then SMS (freeze §1): sms_sent on ok, needs_sms_retry
    # on fail. SMS never breaks a booked record.
    rec = booking_svc.get_record(body.record_id) or {}
    sms_res = sms_svc.send_sms(
        rec.get("phone_e164") or attendee.get("phoneNumber") or "",
        name=attendee.get("name"), slot_utc=slot)
    final_status = sms_res.get("status") or "sms_sent"
    booking_svc.upsert_record(
        body.record_id, status=final_status,
        sms_sid=sms_res.get("sms_sid"), sms_status=final_status,
        consent="yes")

    _audit("booking_confirm", body.record_id,
           booking_ref=created.get("booking_ref"),
           cal_uid=created.get("cal_uid"),
           duplicate=created.get("duplicate"), sms_status=final_status)
    return {"ok": True, "booking_ref": created.get("booking_ref"),
            "cal_uid": created.get("cal_uid"), "status": final_status,
            "duplicate": created.get("duplicate", False),
            "mock": created.get("mock", True)}


# --------------------------------------------------------------------------
# GET /api/records/{id} — operator takeover (build-plan row 8)
# --------------------------------------------------------------------------
@router.get("/api/records/{record_id}")
def get_record(record_id: str,
               authorization: Optional[str] = Header(default=None)
               ) -> Dict[str, Any]:
    _check_operator(authorization)
    rec = booking_svc.get_record(record_id)
    if rec is None:  # Lane A DB fallback when importable
        try:
            from app.db import models as models_mod  # type: ignore
            getter = getattr(models_mod, "get_booking", None)
            if callable(getter):
                rec = getter(record_id)
        except Exception:
            rec = None
    if not rec:
        raise HTTPException(status_code=404, detail="record not found")
    view = dict(rec)
    view["transcript"] = _redact(view.get("transcript"))
    # Photo OCR status (from photo upload linkage; absent by default).
    _ocr = rec.get("photo_ocr_status")
    if _ocr and "ocr_status" not in view:
        view["ocr_status"] = _ocr
    return {"ok": True, "record": view}
