"""CareSetu Lane B — per-turn audit JSON logger (Pass 1 sketch).

Schema: guardrails.md §5. Rules: log passes AND blocks; hash user text
(sha256); redact OTP/Aadhaar/card as [REDACTED]; never store raw PII.

DB import: models only (app/db/models.py exposes bookings/audit_events).
If models are unavailable (Lane A not built yet), fall back to an
in-memory list + stdout JSON line so intake routes keep working.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any, Optional

# Import models only — do NOT create db files (Lane A owns app/db/).
try:  # pragma: no cover - depends on Lane A landing first
    from app.db import models as _models  # type: ignore
except Exception:  # Lane A not present yet in Pass 1
    _models = None

# In-memory fallback ring (also powers the 5-case verify script).
EVENTS: list[dict[str, Any]] = []

VALID_STATES = {"VERIFY", "CONSENT", "COLLECT", "BOOK", "DONE", "ESCALATE"}
VALID_VERDICTS = {"pass", "blocked", "escalated"}
VALID_GUARDRAILS = {
    "pattern_screen", "input_policy", "output_judge", "fail_closed", "none",
}

# --- redaction: OTP / Aadhaar / card -----------------------------------------
# Aadhaar: 12 digits, optionally spaced in 4-4-4 groups. Card: 13-19 digits.
# OTP: standalone 4-8 digit code near the word OTP (else it would eat phones).
_AADHAAR_RE = re.compile(r"(?<!\d)(?<!\d )\b\d{4}\s?\d{4}\s?\d{4}\b(?![ ]?\d)")
_CARD_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_OTP_RE = re.compile(r"(?i)\b(otp)[\s:.-]*(\d{4,8})\b")
_CVV_RE = re.compile(r"(?i)\b(cvv|cvc)[\s:.-]*(\d{3,4})\b")


def redact_pii(text: str | None) -> str | None:
    """Redact OTP/Aadhaar/card/CVV; return redacted text (or None passthrough)."""
    if text is None:
        return None
    out = _OTP_RE.sub(lambda m: f"{m.group(1)} [REDACTED]", text)
    out = _CVV_RE.sub(lambda m: f"{m.group(1)} [REDACTED]", out)
    out = _AADHAAR_RE.sub("[REDACTED]", out)
    # Card pattern would also match Aadhaar; Aadhaar already redacted, so run last.
    out = _CARD_RE.sub("[REDACTED]", out)
    return out


def hash_text(text: str | None) -> str | None:
    """sha256 of the REDACTED text (never hash raw PII — redact first)."""
    if text is None:
        return None
    redacted = redact_pii(text) or ""
    return "sha256:" + hashlib.sha256(redacted.encode("utf-8")).hexdigest()


def build_audit_event(
    *,
    record_id: str,
    state: str,
    actor: str = "system",
    user_text: str | None = None,
    emergency_match: bool = False,
    emergency_keyword: str | None = None,
    identity_verified: bool = False,
    consent: str = "pending",
    slots: dict | None = None,
    guardrail: str = "none",
    guardrail_verdict: str = "pass",
    booking_id: str | None = None,
    idempotency_key: str | None = None,
    handoff_to: str | None = None,
    trace_id: str | None = None,
    timestamp_utc: str | None = None,
) -> dict[str, Any]:
    """Build one §5 audit JSON event. Never includes raw user text."""
    if state not in VALID_STATES:
        raise ValueError(f"bad state: {state!r}")
    if guardrail_verdict not in VALID_VERDICTS:
        raise ValueError(f"bad verdict: {guardrail_verdict!r}")
    if guardrail not in VALID_GUARDRAILS:
        raise ValueError(f"bad guardrail: {guardrail!r}")
    return {
        "record_id": str(record_id),
        "timestamp_utc": timestamp_utc
        or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "state": state,
        "actor": actor,
        "user_text_hash": hash_text(user_text),
        "emergency_match": bool(emergency_match),
        "emergency_keyword": emergency_keyword,
        "identity_verified": bool(identity_verified),
        "consent": consent,
        "slots": slots or {"issue": None, "days": None, "date": None, "time": None, "clinic": None},
        "guardrail": guardrail,
        "guardrail_verdict": guardrail_verdict,
        "booking_id": booking_id,
        "idempotency_key": idempotency_key,
        "handoff_to": handoff_to,
        "trace_id": trace_id,
    }


def log_event(event: dict[str, Any]) -> dict[str, Any]:
    """Persist one audit event: DB row if models exist, else in-memory + stdout.

    Logs passes AND blocks — caller must call for every turn/decision.
    Returns the event (with no raw PII guaranteed: only user_text_hash kept).
    """
    assert "user_text" not in event, "raw user text must never reach the audit log"
    EVENTS.append(event)
    # Best-effort DB write if Lane A models are importable.
    if _models is not None:  # pragma: no cover - needs Lane A + Postgres
        try:
            _models.save_audit_event(event)  # type: ignore[attr-defined]
        except Exception:
            pass
    print(json.dumps(event, ensure_ascii=False))
    return event


def log_turn(**kwargs: Any) -> dict[str, Any]:
    """Build + persist in one call. Convenience wrapper for routes/state."""
    return log_event(build_audit_event(**kwargs))
