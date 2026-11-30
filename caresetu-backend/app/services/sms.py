"""Lane C — Twilio trial-template SMS service (Pass 1 sketch).

Frozen sources:
- interfaces-freeze.md §1 (DONE -> booked, then sms_sent after SMS ok,
  needs_sms_retry on fail), §2 (MOCK_MODE -> sms_sent without Twilio)
- voice-stack.md §2e (trial: template-only Body, verified To), §3 (100 msgs /
  5 recipients / 30-day; 21219/21608), §4 (failed SMS -> needs_sms_retry,
  WebRTC/deferred fallback)
- build-plan.md rows 6/8 + step 6.

Rules: stdlib HTTP + Basic auth only. MOCK_MODE or missing SID/token/from ->
mark sms_sent WITHOUT touching Twilio, never raise. Trial-template note kept
on every body so reviewers know custom bodies are rejected on trial.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import uuid
from typing import Any, Dict, Optional
from urllib import request as _urlrequest
from urllib import parse as _urlparse
from urllib.error import HTTPError, URLError

# Trial shape (voice-stack §2e): Body MUST be a pre-defined template on trial;
# custom bodies are rejected. Keep the [TEMPLATE] marker so the constraint is
# visible in logs and in the dashboard preview.
TRIAL_BODY_PREFIX = "[TEMPLATE]"
SMS_BODY_TEMPLATE = (
    TRIAL_BODY_PREFIX + " Namaste {name} ji, appointment {slot} confirm. - CareSetu"
)
# Terminal Twilio states that flip bookings.status -> needs_sms_retry.
FAILED_MESSAGE_STATUSES = {"failed", "undelivered", "canceled", "cancelled"}
OK_MESSAGE_STATUSES = {"queued", "sent", "delivered", "delivering", "accepted"}

STATUS_SMS_SENT = "sms_sent"
STATUS_NEEDS_RETRY = "needs_sms_retry"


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


def _creds() -> Dict[str, Optional[str]]:
    return {
        "sid": os.getenv("TWILIO_ACCOUNT_SID") or None,
        "token": os.getenv("TWILIO_AUTH_TOKEN") or None,
        "from_number": os.getenv("TWILIO_FROM_NUMBER") or None,
    }


def render_body(name: Optional[str], slot_utc: Optional[str]) -> str:
    """Trial-template body. NOTE (trial trap): on a trial account this exact
    template text must be pre-registered; custom Hindi bodies are rejected."""
    return SMS_BODY_TEMPLATE.format(
        name=(name or "patient").strip() or "patient",
        slot=(slot_utc or "soon").strip() or "soon",
    )


def map_message_status(message_status: Optional[str]) -> str:
    """Twilio MessageStatus -> bookings.status (build-plan row 6)."""
    s = (message_status or "").strip().lower()
    if s in FAILED_MESSAGE_STATUSES:
        return STATUS_NEEDS_RETRY
    return STATUS_SMS_SENT


def verify_twilio_signature(auth_token: Optional[str], url: str,
                            params: Dict[str, str],
                            signature: Optional[str]) -> bool:
    """Standard Twilio request validation: base64(HMAC-SHA1(url + sorted
    k+v, auth_token)). Stdlib only. False on any missing input."""
    if not auth_token or not signature:
        return False
    try:
        payload = url + "".join(k + v for k, v in sorted(params.items()))
        digest = hmac.new(auth_token.encode("utf-8"),
                          payload.encode("utf-8"),
                          hashlib.sha1).digest()
        expected = base64.b64encode(digest).decode("ascii")
        return hmac.compare_digest(expected.strip(), signature.strip())
    except Exception:
        return False


def send_sms(to_e164: str, body: Optional[str] = None, *,
             name: Optional[str] = None, slot_utc: Optional[str] = None,
             status_callback: Optional[str] = None) -> Dict[str, Any]:
    """Send booking-confirmation SMS.

    Returns {ok, status: sms_sent|needs_sms_retry, sms_sid, mock, ...}.
    MOCK_MODE or missing creds -> sms_sent WITHOUT Twilio (freeze §2).
    Trial rejections (21219 unverified To / 21608 / template reject) and any
    transport error -> needs_sms_retry flag path (freeze §1 + voice-stack §4),
    NEVER raises.
    """
    text = body or render_body(name, slot_utc)
    if is_mock():
        return {"ok": True, "status": STATUS_SMS_SENT,
                "sms_sid": f"mock-sms-{uuid.uuid4().hex[:8]}",
                "to": to_e164, "body": text, "mock": True,
                "note": "MOCK_MODE: marked sms_sent without Twilio"}

    creds = _creds()
    if not creds["sid"] or not creds["token"] or not creds["from_number"]:
        # Secrets optional (freeze §2): degrade to mock-sent, never crash.
        return {"ok": True, "status": STATUS_SMS_SENT,
                "sms_sid": f"mock-sms-{uuid.uuid4().hex[:8]}",
                "to": to_e164, "body": text, "mock": True,
                "note": "no Twilio creds: marked sms_sent without Twilio"}

    form: Dict[str, str] = {
        "From": str(creds["from_number"]),
        "To": str(to_e164),
        "Body": text,  # trial-template note: must match pre-defined template
    }
    if status_callback:
        form["StatusCallback"] = status_callback
    basic = base64.b64encode(
        f"{creds['sid']}:{creds['token']}".encode("utf-8")).decode("ascii")
    req = _urlrequest.Request(
        f"https://api.twilio.com/2010-04-01/Accounts/{creds['sid']}/Messages.json",
        data=_urlparse.urlencode(form).encode("utf-8"),
        headers={"Authorization": f"Basic {basic}"},
        method="POST",
    )
    try:
        with _urlrequest.urlopen(req, timeout=15) as resp:
            import json as _json
            try:
                data = _json.loads(resp.read().decode("utf-8", "replace"))
            except Exception:
                data = {}
            sid = str(data.get("sid", f"sms-{uuid.uuid4().hex[:8]}"))
            tw_status = str(data.get("status", "queued"))
            mapped = map_message_status(tw_status)
            return {"ok": mapped == STATUS_SMS_SENT, "status": mapped,
                    "sms_sid": sid, "to": to_e164, "mock": False,
                    "twilio_status": tw_status}
    except HTTPError as e:
        code: Optional[int] = None
        try:
            import json as _json
            detail = _json.loads(e.read().decode("utf-8", "replace") or "{}")
            code = int(detail.get("code")) if detail.get("code") else None
        except Exception:
            detail = {}
        # 21219 (To unverified) / 21608 (unverified sender) -> retry path.
        return {"ok": False, "status": STATUS_NEEDS_RETRY,
                "sms_sid": None, "to": to_e164, "mock": False,
                "twilio_code": code, "http_status": e.code,
                "note": "trial block (21219/21608?) -> WebRTC/deferred fallback"}
    except (URLError, OSError, ValueError):
        return {"ok": False, "status": STATUS_NEEDS_RETRY,
                "sms_sid": None, "to": to_e164, "mock": False,
                "note": "transport error -> needs_sms_retry"}
