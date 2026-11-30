"""Demo helpers: tracker event feed + demo reset/status (backend only).

Endpoints:
- GET  /api/track/:ref/events  ordered timeline [{ts, state, status, actor,
  guardrail_verdict}] built from the Lane B audit log (log_turn store) merged
  with the booking status; unknown ref -> {events: [], status: "unknown"}.
- POST /api/demo/reset          restores 24 seeded slots + clears mock booking
  stores (intake RECORDS, booking store, audit ring). Works keyless. Refuses
  when MOCK_MODE=false unless body {"confirm": true}; never deletes real DB
  rows (in-memory mock stores only).
- GET  /api/demo/status          pre-demo health check {mock,
  seed_slots_count, bookings_count, audit_events_count}.

No secrets, no new deps. Keyless by design (demo data only).
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

router = APIRouter(tags=["demo"])

# Canonical bookings.status progression for the tracker timeline.
_STATUS_ORDER = [
    "listening", "confirming", "booked", "sms_sent",
]
_TERMINAL = {"needs_sms_retry", "escalated", "cancelled"}

# Booking-status milestone -> representative machine state (freeze §1 mapping).
_STATUS_TO_STATE = {
    "listening": "CONSENT",
    "confirming": "COLLECT",
    "booked": "DONE",
    "sms_sent": "DONE",
    "needs_sms_retry": "DONE",
    "escalated": "ESCALATE",
    "cancelled": "ESCALATE",
}

# Lane C booking _audit() event names -> (state, status) fallback, since those
# dicts carry no machine state.
_EVENT_NAME_TO_STATE_STATUS = {
    "slots_check": ("COLLECT", "confirming"),
    "booking_confirm": ("DONE", "booked"),
    "booking_cancel": ("ESCALATE", "cancelled"),
}


def _is_mock() -> bool:
    try:
        from app import config as _cfg

        return bool(getattr(_cfg, "MOCK_MODE", False))
    except Exception:
        pass
    return os.getenv("MOCK_MODE", "").strip().lower() in ("1", "true", "yes")


def _seed_slots_count() -> int:
    try:
        from app.db.seed import SEED_SLOT_COUNT, get_seed_slots

        try:
            return len(get_seed_slots())
        except Exception:
            return int(SEED_SLOT_COUNT)
    except Exception:
        return 24


def _resolve_record(ref: str) -> Optional[Dict[str, Any]]:
    try:
        from app.routes import intake as _intake

        return _intake.get_by_ref(ref)
    except Exception:
        return None


def _audit_events_for(record_id: str) -> List[Dict[str, Any]]:
    try:
        from app.guardrails import audit as _audit
    except Exception:
        return []
    out: List[Dict[str, Any]] = []
    for ev in getattr(_audit, "EVENTS", []) or []:
        try:
            if isinstance(ev, dict) and str(ev.get("record_id")) == str(record_id):
                out.append(ev)
        except Exception:
            continue
    return out


def _timeline_entry(ev: Dict[str, Any]) -> Dict[str, Any]:
    """Normalise one audit-log dict to {ts, state, status, actor, verdict}.

    Handles both proper log_turn events (timestamp_utc/state/guardrail_verdict)
    and Lane C booking _audit dicts (event name, no timestamp/state).
    """
    ts = ev.get("timestamp_utc") or ev.get("ts_utc") or ev.get("ts") or ""
    actor = ev.get("actor") or "system"
    verdict = ev.get("guardrail_verdict") or ev.get("verdict") or "pass"
    state = ev.get("state")
    status = ev.get("status")
    if not state or not status:
        fallback = _EVENT_NAME_TO_STATE_STATUS.get(str(ev.get("event") or ""))
        if fallback:
            state = state or fallback[0]
            status = status or fallback[1]
    if not state:
        state = "CONSENT"
    if not status:
        try:
            from app.state import MACHINE_TO_BOOKING_STATUS as _MAP

            status = _MAP.get(str(state), "listening")
        except Exception:
            status = "listening"
    return {
        "ts": ts,
        "state": state,
        "status": status,
        "actor": actor,
        "guardrail_verdict": verdict,
    }


def _expected_progression(final_status: Optional[str]) -> List[str]:
    """Ordered status milestones implied by the current booking status."""
    final = (final_status or "listening").strip() or "listening"
    if final in _TERMINAL:
        base = ["listening", "confirming", "booked"]
        # sms_sent terminal (e.g. needs_sms_retry) implies the booked step ran.
        return base + [final]
    if final not in _STATUS_ORDER:
        return ["listening"]
    return _STATUS_ORDER[: _STATUS_ORDER.index(final) + 1]


@router.get("/api/track/{ref}/events")
async def track_events(ref: str) -> Dict[str, Any]:
    """Ordered tracker timeline for one booking_ref."""
    rec = _resolve_record(ref)
    if rec is None:
        return {"ref": (ref or "").strip().upper(), "status": "unknown",
                "slot_utc": None, "events": []}
    record_id = str(rec.get("record_id") or rec.get("id") or "")
    audit_evs = _audit_events_for(record_id) if record_id else []
    entries = [_timeline_entry(ev) for ev in audit_evs]

    # Merge booking status: ensure the implied progression
    # listening -> confirming -> booked -> sms_sent is represented in order,
    # synthesising milestone entries for steps the audit ring never logged
    # (e.g. Lane C status writes). Audited entries keep their place first.
    seen = [e["status"] for e in entries]
    for milestone in _expected_progression(rec.get("status")):
        if milestone not in seen:
            entries.append({
                "ts": rec.get("created_at") or rec.get("slot_utc") or "",
                "state": _STATUS_TO_STATE.get(milestone, "CONSENT"),
                "status": milestone,
                "actor": "system",
                "guardrail_verdict": "pass",
            })
            seen.append(milestone)

    order = {s: i for i, s in enumerate(_STATUS_ORDER + sorted(_TERMINAL))}
    entries.sort(key=lambda e: order.get(e["status"], 99))
    return {"ref": (ref or "").strip().upper(), "status": rec.get("status"),
            "slot_utc": rec.get("slot_utc"), "events": entries}


@router.get("/api/demo/status")
async def demo_status() -> Dict[str, Any]:
    """Pre-demo health check (keyless)."""
    bookings_count = 0
    try:
        from app.services import booking as _bsvc

        bookings_count = len(getattr(_bsvc, "_RECORDS", {}) or {})
    except Exception:
        bookings_count = 0
    try:
        from app.routes import intake as _intake

        ids: set = set(getattr(_intake, "RECORDS", {}) or {})
        try:
            from app.services import booking as _bsvc2

            ids |= set(getattr(_bsvc2, "_RECORDS", {}) or {})
        except Exception:
            pass
        bookings_count = len(ids)
    except Exception:
        pass
    try:
        from app.guardrails import audit as _audit

        audit_count = len(getattr(_audit, "EVENTS", []) or [])
    except Exception:
        audit_count = 0
    return {"mock": _is_mock(), "seed_slots_count": _seed_slots_count(),
            "bookings_count": bookings_count,
            "audit_events_count": audit_count}


@router.post("/api/demo/reset")
async def demo_reset(request: Request) -> JSONResponse:
    """Restore 24 seeded slots + clear mock booking stores (keyless).

    Mock mode: clears in-memory RECORDS/booking/audit stores and refreshes the
    seed-slot cache. Non-mock (real DB): refuses with 403 unless the body is
    {"confirm": true} — and even then only in-memory mock stores are cleared,
    never real DB rows.
    """
    try:
        payload = await request.json()
        if not isinstance(payload, dict):
            payload = {}
    except Exception:
        payload = {}
    confirmed = bool(payload.get("confirm") is True)
    if not _is_mock() and not confirmed:
        raise HTTPException(
            status_code=403,
            detail="refusing reset with MOCK_MODE=false without {\"confirm\": true}",
        )

    cleared_records = 0
    cleared_bookings = 0
    cleared_audit = 0
    try:
        from app.routes import intake as _intake

        cleared_records = len(getattr(_intake, "RECORDS", {}) or {})
        getattr(_intake, "RECORDS", {}).clear()
        getattr(_intake, "REF_INDEX", {}).clear()
    except Exception:
        pass
    try:
        from app.services import booking as _bsvc

        cleared_bookings = len(getattr(_bsvc, "_RECORDS", {}) or {})
        for _name in ("_RECORDS", "_BY_REF", "_BY_IDEMPOTENCY", "_BROWSED"):
            try:
                getattr(_bsvc, _name).clear()
            except Exception:
                pass
        try:
            _bsvc._SEED_CACHE = None  # type: ignore[attr-defined]
        except Exception:
            pass
    except Exception:
        pass
    try:
        from app.guardrails import audit as _audit

        cleared_audit = len(getattr(_audit, "EVENTS", []) or [])
        try:
            del getattr(_audit, "EVENTS")[:]
        except Exception:
            pass
    except Exception:
        pass

    seed_count = _seed_slots_count()
    # Refresh the app-state seed fixture (lazy import: avoids circulars —
    # main.py imports this router at boot).
    try:
        from app.db.seed import get_seed_slots as _seed_slots

        try:
            import app.main as _main  # type: ignore

            _main.app.state.seed_slots = _seed_slots()
        except Exception:
            pass
    except Exception:
        pass

    return JSONResponse({"ok": True, "seed_slots_count": seed_count,
                         "cleared_records": cleared_records,
                         "cleared_bookings": cleared_bookings,
                         "cleared_audit_events": cleared_audit,
                         "mock": _is_mock()})
