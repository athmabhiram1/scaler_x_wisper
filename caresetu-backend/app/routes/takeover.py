"""Operator warm-transfer takeover (build-plan row 8 follow-up).

POST /api/records/{id}/takeover {coordinator} -> {ok, status, handoff_to}
- Operator Bearer auth (same mock rule as booking.py: `Bearer test-token`).
- Sets status=escalated, writes audit event
  (guardrail="warm_transfer", verdict="handoff_accepted", handoff_to).
- 401 without auth, 404 on unknown id. No secrets, MOCK_MODE works.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from app.services import booking as booking_svc

router = APIRouter(tags=["takeover"])


def _is_mock() -> bool:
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
    """Row 8 auth. Mock accepts `Bearer test-token`."""
    if _is_mock() and (authorization or "").strip() == "Bearer test-token":
        return
    expected = _operator_token()
    if expected and (authorization or "").strip() == f"Bearer {expected}":
        return
    raise HTTPException(status_code=401, detail="operator auth required")


def _audit_takeover(record_id: str, handoff_to: str) -> None:
    """Best-effort audit write (guarded: never breaks the request)."""
    try:
        from app.guardrails import audit as audit_mod  # type: ignore

        log_event = getattr(audit_mod, "log_event", None)
        if callable(log_event):
            ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            log_event({
                "record_id": str(record_id),
                "event": "takeover",
                "timestamp_utc": ts,
                "ts": ts,
                "state": "ESCALATE",
                "status": "escalated",
                "actor": "operator",
                "guardrail": "warm_transfer",
                "guardrail_verdict": "handoff_accepted",
                "verdict": "handoff_accepted",
                "handoff_to": handoff_to,
            })
    except Exception:
        pass


class TakeoverIn(BaseModel):
    coordinator: str = Field(default="Coordinator")


@router.post("/api/records/{record_id}/takeover")
def takeover_record(
    record_id: str,
    body: TakeoverIn,
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _check_operator(authorization)
    rec = booking_svc.get_record(record_id)
    if rec is None:
        try:
            from app.routes import intake as intake_mod  # type: ignore

            rec = (getattr(intake_mod, "RECORDS", {}) or {}).get(str(record_id))
        except Exception:
            rec = None
    if rec is None:
        try:
            from app.db import models as models_mod  # type: ignore

            getter = getattr(models_mod, "get_booking", None)
            if callable(getter):
                rec = getter(record_id)
        except Exception:
            rec = None
    if not rec:
        raise HTTPException(status_code=404, detail="record not found")
    coordinator = (body.coordinator or "").strip() or "Coordinator"
    booking_svc.upsert_record(record_id, status="escalated",
                              handoff_to=coordinator)
    try:
        from app.routes import intake as intake_mod  # type: ignore

        existing = (getattr(intake_mod, "RECORDS", {}) or {}).get(str(record_id))
        if isinstance(existing, dict):
            existing["status"] = "escalated"
            existing["handoff_to"] = coordinator
    except Exception:
        pass
    _audit_takeover(record_id, coordinator)
    return {"ok": True, "status": "escalated", "handoff_to": coordinator}
