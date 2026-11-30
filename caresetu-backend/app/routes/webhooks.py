"""Lane C — inbound webhooks (Pass 1 sketch, 2026-11-27).

Endpoints (build-plan rows 5, 6):
- POST /webhooks/cal        raw body + x-cal-signature-256 HMAC-SHA256 verify;
                            401 on bad sig; parse BOOKING_CREATED/RESCHEDULED/
                            CANCELLED (+ flat MEETING_*); update record;
                            ALWAYS 200 fast after verify
- POST /webhooks/sms-status Twilio form (MessageSid, MessageStatus) with
                            X-Twilio-Signature verify; failed/undelivered ->
                            status=needs_sms_retry; always 200 fast

Frozen wiring (freeze §4): main.py (Lane A) owns raw-body capture — this file
only uses `await request.body()` (bytes preserved BEFORE any JSON parsing)
and verifies. Voice-stack §2c holds the HMAC reference.

MOCK_MODE: secrets optional — signature check is skipped but logged as
mock-skip so the keyless round-trip works; live mode enforces 401 on bad sig.
"""

from __future__ import annotations

import hashlib
import hmac
import os
from typing import Any, Dict, Optional

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.services import booking as booking_svc
from app.services import sms as sms_svc

router = APIRouter(tags=["webhooks"])

CAL_SIG_HEADER = "x-cal-signature-256"
TWILIO_SIG_HEADER = "x-twilio-signature"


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


# --------------------------------------------------------------------------
# Cal.com HMAC verify (voice-stack §2c — timing-safe compare, lowercase hex)
# --------------------------------------------------------------------------
def verify_cal_signature(raw: bytes, sig_header: Optional[str],
                         secret: Optional[str]) -> bool:
    if not sig_header or not secret:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw,
                        hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig_header.strip().lower().encode("utf-8"),
                               expected.encode("utf-8"))


def _cal_update_from_event(event: Dict[str, Any]) -> Dict[str, Any]:
    """Map Cal payload -> record update. `payload ?? event` (MEETING_* flat).

    Returns {matched: bool, record_id?, booking_ref?, status?...} for logs.
    """
    data = event.get("payload") if isinstance(event.get("payload"), dict) \
        else event
    trigger = str(event.get("triggerEvent") or data.get("triggerEvent")
                  or event.get("type") or data.get("type") or "").upper()
    uid = str(data.get("bookingUid") or data.get("uid")
              or data.get("bookingId") or "")
    booking_ref = str(data.get("booking_ref") or data.get("bookingRef") or "")
    record_id = str(data.get("transcript_id")
                    or (data.get("metadata") or {}).get("transcript_id")
                    if isinstance(data.get("metadata"), dict) else ""
                    or "")

    if "CANCEL" in trigger:
        status = "cancelled"
    elif "RESCHED" in trigger:
        status = "confirming"  # back to agent: re-offer nearest-3 flow
    elif "CREAT" in trigger or "MEETING_STARTED" in trigger or uid:
        status = "booked"
    elif "MEETING_ENDED" in trigger:
        status = "booked"
    else:
        status = "booked"  # unknown-but-authentic event: keep booked, audit it

    matched = False
    if booking_ref:
        rec = booking_svc.resolve_by_ref(booking_ref)
        if rec:
            booking_svc.upsert_record(rec["record_id"], status=status,
                                      cal_uid=uid or rec.get("cal_uid"))
            matched = True
    if not matched and record_id and booking_svc.get_record(record_id):
        booking_svc.upsert_record(record_id, status=status,
                                  cal_uid=uid or None)
        matched = True
    return {"matched": matched, "trigger": trigger or "unknown",
            "booking_ref": booking_ref or None, "record_id": record_id or None,
            "status": status, "cal_uid": uid or None}


@router.post("/webhooks/cal")
async def cal_webhook(request: Request) -> JSONResponse:
    raw = await request.body()  # raw bytes BEFORE any JSON parse (freeze §4)
    sig = request.headers.get(CAL_SIG_HEADER)
    secret = os.getenv("CAL_WEBHOOK_SECRET")

    if is_mock() and not secret:
        verified, mock_skip = True, True
    else:
        verified, mock_skip = verify_cal_signature(raw, sig, secret), False
    if not verified:
        # Fail-closed auth, fast reject (rows 5: 401 on bad sig).
        return JSONResponse(status_code=401,
                            content={"ok": False, "error": "bad signature"})

    try:
        import json as _json
        event = _json.loads(raw.decode("utf-8") or "{}")
        if not isinstance(event, dict):
            event = {}
    except Exception:
        event = {}
    outcome = _cal_update_from_event(event)
    outcome["mock"] = mock_skip
    # 200 fast: DB write already done inline (in-memory); Lane A persistence
    # hook runs here when models exist — never awaited past this response.
    return JSONResponse(status_code=200, content={"ok": True, **outcome})


# --------------------------------------------------------------------------
# Twilio SMS status callback (build-plan row 6)
# --------------------------------------------------------------------------
@router.post("/webhooks/sms-status")
async def sms_status_webhook(request: Request) -> JSONResponse:
    form = await request.form()
    params = {str(k): str(v) for k, v in form.multi_items()
              } if hasattr(form, "multi_items") else dict(form)
    sid = params.get("MessageSid", "")
    msg_status = params.get("MessageStatus", "")
    signature = (request.headers.get(TWILIO_SIG_HEADER)
                 or request.headers.get("X-Twilio-Signature"))

    if is_mock() and not os.getenv("TWILIO_AUTH_TOKEN"):
        verified, mock_skip = True, True
    else:
        url = str(request.url)
        verified = sms_svc.verify_twilio_signature(
            os.getenv("TWILIO_AUTH_TOKEN"), url, params, signature)
        mock_skip = False
    if not verified:
        return JSONResponse(status_code=401,
                            content={"ok": False, "error": "bad signature"})

    mapped = sms_svc.map_message_status(msg_status)
    matched = False
    for rid, rec in list(booking_svc._RECORDS.items()):
        if rec.get("sms_sid") == sid:
            booking_svc.upsert_record(rid, sms_status=msg_status.lower(),
                                      status=mapped)
            matched = True
    # Always 200 fast (row 6) — unmatched Sids still ack (stale/retried posts).
    return JSONResponse(status_code=200,
                        content={"ok": True, "status": mapped,
                                 "matched": matched, "mock": mock_skip})
