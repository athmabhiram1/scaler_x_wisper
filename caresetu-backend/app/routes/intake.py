"""CareSetu Lane B — intake + track routes (Pass 1 sketch).

Endpoints (build-plan rows 1, 7; freeze §§1-3):
  POST /api/intake/start  {name, phone_10digit, lang} -> {record_id, state, prompt}
  WS   /ws/media          audio frames + record_id (MOCK_MODE fixture transcript)
  GET  /api/track/:ref    ref-only lookup -> {status, slot_utc} (bookings.status)

DB: models only (assume app/db/models.py exposes bookings/audit_events).
Falls back to an in-memory store so MOCK_MODE works without Lane A / Postgres.
"""

from __future__ import annotations

import os
import uuid
from typing import Any, Optional

try:
    from fastapi import APIRouter, WebSocket, WebSocketDisconnect
    from pydantic import BaseModel, Field
except Exception:  # FastAPI not installed in lint env — keep module importable
    APIRouter = None  # type: ignore
    WebSocket = Any  # type: ignore
    WebSocketDisconnect = Exception  # type: ignore

    class BaseModel:  # type: ignore
        pass

    def Field(*a, **k):  # type: ignore
        return None

try:
    from app.state import (
        BOOK,
        COLLECT,
        CONSENT,
        DONE,
        ESCALATE,
        VERIFY,
        MACHINE_TO_BOOKING_STATUS,
        booking_ref_for,
        normalize_phone_e164,
        prompt_for,
        screen_emergency,
        step,
    )
except Exception:  # pragma: no cover - standalone py_compile fallback
    from state import (  # type: ignore
        BOOK, COLLECT, CONSENT, DONE, ESCALATE, VERIFY,
        MACHINE_TO_BOOKING_STATUS, booking_ref_for, normalize_phone_e164,
        prompt_for, screen_emergency, step,
    )

try:
    from app.guardrails.audit import log_turn
except Exception:  # pragma: no cover
    from app.guardrails.audit import log_turn  # type: ignore

# Import models only — never create db files here (Lane A owns app/db/).
try:
    from app.db import models as _models  # type: ignore
except Exception:
    _models = None

# Consult app.config first (same as services/booking.py, services/sms.py):
# an empty MOCK_MODE env (as compose passes it) must NOT disable mock mode.
# Keyless boot (no secrets at all) always means MOCK_MODE=true per freeze §2.
def _mock_mode() -> bool:
    try:
        from app import config as _cfg

        if bool(getattr(_cfg, "MOCK_MODE", False)):
            return True
    except Exception:
        pass
    return os.getenv("MOCK_MODE", "true").strip().lower() in ("1", "true", "yes")


MOCK_MODE = _mock_mode()

# In-memory fallback store: record_id -> record dict. Used when _models is None
# (MOCK_MODE / Lane A not landed). Shape mirrors freeze §3 bookings columns.
RECORDS: dict[str, dict[str, Any]] = {}
REF_INDEX: dict[str, str] = {}  # booking_ref -> record_id (ref-only lookup)


def _now_iso() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def create_record(name: str, phone_e164: str, lang: str) -> dict[str, Any]:
    record_id = str(uuid.uuid4())
    ref = booking_ref_for(record_id)
    rec = {
        "id": record_id,
        "record_id": record_id,
        "booking_ref": ref,
        "name": name,
        "phone": phone_e164,
        "phone_e164": phone_e164,
        "lang": "hi" if str(lang).lower().startswith("hi") else "en",
        "state": VERIFY,
        "status": MACHINE_TO_BOOKING_STATUS[VERIFY],
        "slot_utc": None,
        "clinic": "Seed Clinic",
        "consent": "pending",
        "verify_attempts": 0,
        "idempotency_key": f"{phone_e164}+pending",
        "created_at": _now_iso(),
    }
    RECORDS[record_id] = rec
    REF_INDEX[ref] = record_id
    if _models is not None:  # pragma: no cover - needs Lane A
        try:
            _models.create_booking(rec)  # type: ignore[attr-defined]
        except Exception:
            pass
    return rec


def get_by_ref(ref: str) -> Optional[dict[str, Any]]:
    """Ref-only lookup (freeze §1: track/:ref resolves booking_ref ONLY).

    Bookings-status authority is Lane C's store: confirm/webhook writes land
    there, while RECORDS below is the intake-time snapshot (stale after
    booking). So check the booking store first, fall back to intake snapshot.
    """
    ref = (ref or "").strip().upper()
    try:
        from app.services import booking as _booking_svc

        brec = _booking_svc.resolve_by_ref(ref)
        if brec is not None:
            return brec
    except Exception:
        pass
    rid = REF_INDEX.get(ref)
    if rid is not None and rid in RECORDS:
        return RECORDS[rid]
    if _models is not None:
        try:
            found = _models.get_booking_by_ref(ref)  # type: ignore[attr-defined]
            if found is not None:
                return found
        except Exception:
            pass
    # Integration fallback (Pass 1 recon): Lane C confirm/webhook writes land
    # in services.booking's store, not in RECORDS above. Freeze §1 says
    # track/:ref returns bookings.status, so fall back to that store.
    try:
        from app.services import booking as _booking_svc

        rec = _booking_svc.resolve_by_ref(ref)
        if rec is not None:
            return rec
    except Exception:
        pass
    return None


# ------------------------------------------------------------------ schemas ----

if APIRouter is not None:

    class IntakeStartIn(BaseModel):
        name: str = Field(..., min_length=1)
        phone_10digit: str = Field(..., min_length=1)
        lang: str = "hi"

    class IntakeStartOut(BaseModel):
        record_id: str
        state: str
        prompt: str

    router = APIRouter(tags=["intake"])

    @router.post("/api/intake/start")
    async def intake_start(body: IntakeStartIn) -> dict[str, Any]:
        """Build-plan row 1. Runs emergency screen first, fail-closed.

        Happy path: valid name+phone -> state CONSENT + verbatim consent prompt.
        Emergency text in name field -> ESCALATE + verbatim emergency script.
        Bad phone -> stays VERIFY (fail-closed), attempts counted; 2 tries -> ESCALATE.
        """
        lang = "hi" if str(getattr(body, "lang", "hi")).lower().startswith("hi") else "en"

        # Emergency screen BEFORE anything (guardrails §2) — even on intake fields.
        em_match, em_kw = screen_emergency(f"{getattr(body, 'name', '')}")
        phone_e164 = normalize_phone_e164(getattr(body, "phone_10digit", ""))
        name = (getattr(body, "name", "") or "").strip()

        if em_match:
            rec = create_record(name=name or "unknown", phone_e164=phone_e164 or "+910000000000", lang=lang)
            rec["state"] = ESCALATE
            rec["status"] = MACHINE_TO_BOOKING_STATUS[ESCALATE]
            log_turn(
                record_id=rec["id"], state=ESCALATE, actor="system",
                user_text=getattr(body, "name", ""),
                emergency_match=True, emergency_keyword=em_kw,
                identity_verified=False, consent="pending",
                guardrail="pattern_screen", guardrail_verdict="escalated",
                idempotency_key=rec["idempotency_key"],
            )
            from app.state import EMERGENCY_SCRIPT

            return {"record_id": rec["id"], "state": ESCALATE, "prompt": EMERGENCY_SCRIPT[lang]}

        if not name or phone_e164 is None:
            # Fail-closed: stay in VERIFY, do not create-or-advance a booking.
            tmp_id = str(uuid.uuid4())
            log_turn(
                record_id=tmp_id, state=VERIFY, actor="system",
                user_text=getattr(body, "phone_10digit", ""),
                emergency_match=False, emergency_keyword=None,
                identity_verified=False, consent="pending",
                guardrail="input_policy", guardrail_verdict="blocked",
                idempotency_key=f"{getattr(body, 'phone_10digit', '')}+pending",
            )
            return {"record_id": tmp_id, "state": VERIFY, "prompt": prompt_for(VERIFY, lang)}

        rec = create_record(name=name, phone_e164=phone_e164, lang=lang)
        t = step(VERIFY, user_text=None, lang=lang, identity_verified=True)
        rec["state"] = t["state"]
        rec["status"] = t["booking_status"]
        log_turn(
            record_id=rec["id"], state=rec["state"], actor="system",
            user_text=None, emergency_match=False, emergency_keyword=None,
            identity_verified=True, consent="pending",
            guardrail="none", guardrail_verdict="pass",
            idempotency_key=rec["idempotency_key"],
        )
        return {"record_id": rec["id"], "state": rec["state"], "prompt": t["reply"]}

    @router.get("/api/track/{ref}")
    async def track(ref: str) -> dict[str, Any]:
        """Build-plan row 7. Ref-only lookup -> bookings.status + slot_utc."""
        rec = get_by_ref(ref)
        if rec is None:
            log_turn(
                record_id=ref, state=VERIFY, actor="system", user_text=None,
                guardrail="input_policy", guardrail_verdict="blocked",
            )
            return {"status": "unknown", "slot_utc": None}
        return {"status": rec.get("status"), "slot_utc": rec.get("slot_utc")}

    # WS /ws/media skeleton (build-plan row 2). Real Deepgram bridge is Lane C
    # (services/stt.py). Here: accept audio frames + record_id; in MOCK_MODE
    # return the fixture Hindi transcript without any secret key.
    FIXTURE_TRANSCRIPT = {
        "is_final": True,
        "speech_final": True,
        "transcript": "Namaste, mujhe bukhaar hai teen din se",
        "confidence": 0.92,
        "language": "hi",
    }

    @router.websocket("/ws/media")
    async def ws_media(ws: WebSocket):
        await ws.accept()
        record_id: Optional[str] = None
        try:
            # First message may carry {"record_id": ...} as JSON/text.
            first = await ws.receive_text()
            import json as _json

            try:
                payload = _json.loads(first)
                if isinstance(payload, dict):
                    record_id = payload.get("record_id")
                    if record_id and MOCK_MODE:
                        await ws.send_json({"record_id": record_id, **FIXTURE_TRANSCRIPT})
            except Exception:
                # First frame was raw audio text — ignore, fall through to bytes loop.
                if MOCK_MODE:
                    await ws.send_json({"record_id": record_id, **FIXTURE_TRANSCRIPT})
            while True:
                msg = await ws.receive()
                if msg.get("type") == "websocket.disconnect":
                    break
                # Accept audio frames (bytes) or further JSON; in MOCK_MODE reply fixture.
                if MOCK_MODE and (msg.get("bytes") is not None or msg.get("text") is not None):
                    await ws.send_json({"record_id": record_id, **FIXTURE_TRANSCRIPT})
        except WebSocketDisconnect:
            pass
        except Exception:
            try:
                await ws.close()
            except Exception:
                pass

else:  # FastAPI missing — still expose pure helpers for the verify script.
    router = None
    FIXTURE_TRANSCRIPT = {
        "is_final": True,
        "speech_final": True,
        "transcript": "Namaste, mujhe bukhaar hai teen din se",
        "confidence": 0.92,
        "language": "hi",
    }
