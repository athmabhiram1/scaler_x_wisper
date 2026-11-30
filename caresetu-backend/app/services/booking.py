"""Lane C — Cal.com v2 client: slots -> reserve -> book (Pass 1 sketch).

Frozen sources:
- interfaces-freeze.md §3 (idempotency UNIQUE phone_e164+slot_utc+eventTypeId;
  double-book returns existing booking_ref), §5 (slots hdr 2024-09-04,
  bookings hdr 2026-02-25; confirm ONLY a start_utc from slots/check; 409 ->
  nearest 3), §2 (MOCK_MODE -> fake cal_uid=mock-<REF>, 24 seeded slots)
- voice-stack.md §2a/2b/2c (slots-first order, booking payload, no HMAC here)
- build-plan.md rows 3/4 + step 5.

Rules: stdlib HTTP only (no new deps); missing CAL_API_KEY or MOCK_MODE=true
-> seeded/mock path, never crash, never raise for transport errors (returns
structured error dicts / falls back to seed). No secrets in code.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib import request as _urlrequest
from urllib import parse as _urlparse
from urllib.error import HTTPError, URLError

# --------------------------------------------------------------------------
# Frozen Cal.com versions (freeze §5 — two versions, NOT a bug)
# --------------------------------------------------------------------------
CAL_BASE = "https://api.cal.com"
SLOTS_API_VERSION = "2024-09-04"      # slots endpoints only
BOOKINGS_API_VERSION = "2026-02-25"   # bookings endpoints only
TIME_ZONE_DEFAULT = "Asia/Kolkata"

# Seed shape (freeze §2 + build-plan step 2): 3 clinics x 8 slots = 24.
SEED_CLINICS = ["Seed Clinic A", "Seed Clinic B", "Seed Clinic C"]
SEED_SLOTS_PER_CLINIC = 8
SEED_SLOT_MINUTES = 30
# 09:00 IST = 03:30 UTC.
SEED_FIRST_SLOT_UTC_HOUR = 3
SEED_FIRST_SLOT_UTC_MINUTE = 30

BOOKING_STATUS_BOOKED = "booked"

# --------------------------------------------------------------------------
# Lane A/B reuse (guarded: assume shapes per freeze, never hard-require)
# --------------------------------------------------------------------------
try:  # Lane B state machine helpers (already in repo)
    from app.state import (  # type: ignore
        booking_ref_for as _lane_booking_ref,
        normalize_phone_e164 as _lane_normalize_phone,
    )
except Exception:  # Lane B not present yet -> local fallbacks below
    _lane_booking_ref = None  # type: ignore
    _lane_normalize_phone = None  # type: ignore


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


def get_api_key() -> Optional[str]:
    return os.getenv("CAL_API_KEY") or None


def get_event_type_id(explicit: Optional[int] = None) -> int:
    if explicit:
        return int(explicit)
    try:
        return int(os.getenv("CAL_EVENT_TYPE_ID", "123"))
    except Exception:
        return 123


# --------------------------------------------------------------------------
# Normalization + idempotency (freeze §3)
# --------------------------------------------------------------------------
def normalize_phone_e164(raw: Optional[str]) -> Optional[str]:
    """E.164: strip spaces, assume +91 if 10 digits starting 6-9."""
    if _lane_normalize_phone is not None:
        try:
            return _lane_normalize_phone(raw)
        except Exception:
            pass
    if not raw:
        return None
    digits = "".join(c for c in str(raw) if c.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        return f"+{digits}"
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10 and digits[0] in "6789":
        return f"+91{digits}"
    if digits.startswith("91") and len(digits) == 12:
        return f"+{digits}"
    return f"+{digits}" if digits else None


def normalize_slot_utc(raw: Optional[str]) -> Optional[str]:
    """slot_utc -> UTC ISO-8601 (Z). None when unparseable."""
    if not raw:
        return None
    try:
        text = str(raw).strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return None


def idempotency_key(phone_e164: str, slot_utc: str, event_type_id: int) -> str:
    """UNIQUE(phone_e164, slot_utc, event_type_id) — freeze §3."""
    return f"{phone_e164}|{slot_utc}|{int(event_type_id)}"


def booking_ref_for(record_id: str) -> str:
    """booking_ref = CS- + first 5 hex chars of id, uppercase (freeze §1)."""
    if _lane_booking_ref is not None:
        try:
            return _lane_booking_ref(record_id)
        except Exception:
            pass
    try:
        hexpart = uuid.UUID(str(record_id)).hex.upper()
    except Exception:
        hexpart = uuid.uuid5(uuid.NAMESPACE_URL, str(record_id)).hex.upper()
    return f"CS-{hexpart[:5]}"


# --------------------------------------------------------------------------
# In-memory Pass-1 store (Lane A Postgres owns persistence; this keeps the
# mock round-trip working with zero keys and no DB. Routes prefer Lane A
# models when importable and mirror into this store.)
# --------------------------------------------------------------------------
_RECORDS: Dict[str, Dict[str, Any]] = {}       # record_id -> record dict
_BY_REF: Dict[str, str] = {}                   # booking_ref -> record_id
_BY_IDEMPOTENCY: Dict[str, str] = {}           # idem key -> record_id
_BROWSED: Dict[str, set] = {}                  # record_id -> {start_utc,...}
_SEED_CACHE: Optional[List[Dict[str, Any]]] = None


def upsert_record(record_id: str, **fields: Any) -> Dict[str, Any]:
    rec = _RECORDS.setdefault(str(record_id), {"record_id": str(record_id)})
    rec.update(fields)
    ref = fields.get("booking_ref") or rec.get("booking_ref")
    if ref:
        _BY_REF[str(ref)] = str(record_id)
    idem = fields.get("idempotency_key") or rec.get("idempotency_key")
    if idem:
        _BY_IDEMPOTENCY[str(idem)] = str(record_id)
    return rec


def get_record(record_id: str) -> Optional[Dict[str, Any]]:
    return _RECORDS.get(str(record_id))


def resolve_by_ref(booking_ref: str) -> Optional[Dict[str, Any]]:
    """track/:ref resolves booking_ref ONLY (freeze §1, for Lane B reuse)."""
    rid = _BY_REF.get(str(booking_ref))
    return _RECORDS.get(rid) if rid else None


def find_by_idempotency(key: str) -> Optional[Dict[str, Any]]:
    rid = _BY_IDEMPOTENCY.get(str(key))
    return _RECORDS.get(rid) if rid else None


def mark_slots_browsed(record_id: str, slots: List[Dict[str, Any]]) -> None:
    seen = _BROWSED.setdefault(str(record_id), set())
    for s in slots:
        if s.get("start_utc"):
            seen.add(s["start_utc"])


def is_browsed(record_id: str, start_utc: str) -> bool:
    """Slots-first gate (freeze §5): confirm ONLY a start from slots/check."""
    return start_utc in _BROWSED.get(str(record_id), set())


# --------------------------------------------------------------------------
# Seed slots: 24 (3 clinics x 8), anchored next-day 09:00 IST
# --------------------------------------------------------------------------
def _seed_base_day(from_date: Optional[datetime] = None) -> datetime:
    now = from_date or datetime.now(timezone.utc)
    base = (now + timedelta(days=1)).replace(
        hour=SEED_FIRST_SLOT_UTC_HOUR, minute=SEED_FIRST_SLOT_UTC_MINUTE,
        second=0, microsecond=0)
    return base


def seed_slots(event_type_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Deterministic 24 seeded slots (frozen mock contract)."""
    global _SEED_CACHE
    if _SEED_CACHE is not None:
        return [dict(s) for s in _SEED_CACHE]
    base = _seed_base_day()
    slots: List[Dict[str, Any]] = []
    for clinic in SEED_CLINICS:
        for i in range(SEED_SLOTS_PER_CLINIC):
            dt = base + timedelta(minutes=SEED_SLOT_MINUTES * i)
            slots.append({
                "start_utc": dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "clinic": clinic,
                "eventTypeId": get_event_type_id(event_type_id),
            })
    _SEED_CACHE = slots
    return [dict(s) for s in slots]


def nearest_slots(anchor_utc: str, slots: List[Dict[str, Any]],
                  n: int = 3) -> List[Dict[str, Any]]:
    """409 path (freeze §5 + voice-stack §4): nearest n slots, no silent
    double-book."""
    try:
        anchor = datetime.fromisoformat(anchor_utc.replace("Z", "+00:00"))
    except Exception:
        return list(slots[:n])

    def _dist(s: Dict[str, Any]) -> float:
        try:
            dt = datetime.fromisoformat(s["start_utc"].replace("Z", "+00:00"))
            return abs((dt - anchor).total_seconds())
        except Exception:
            return float("inf")

    return sorted(slots, key=_dist)[:n]


# --------------------------------------------------------------------------
# Live HTTP (stdlib only). Any failure -> caller falls back, never raises.
# --------------------------------------------------------------------------
def _http_json(method: str, url: str, headers: Dict[str, str],
               payload: Optional[Dict[str, Any]] = None,
               timeout: int = 15) -> Tuple[int, Any]:
    data = None
    req_headers = dict(headers)
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    req = _urlrequest.Request(url, data=data, headers=req_headers,
                              method=method.upper())
    try:
        with _urlrequest.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
            try:
                return resp.status, json.loads(body) if body else {}
            except Exception:
                return resp.status, {"raw": body}
    except HTTPError as e:
        try:
            body = e.read().decode("utf-8", "replace")
            try:
                return e.code, json.loads(body) if body else {}
            except Exception:
                return e.code, {"raw": body}
        except Exception:
            return e.code, {}
    except (URLError, OSError, ValueError):
        return 0, {"error": "transport_unreachable"}


def _slots_headers() -> Dict[str, str]:
    headers = {"cal-api-version": SLOTS_API_VERSION}
    key = get_api_key()
    if key:
        headers["Authorization"] = f"Bearer {key}"
    return headers


def _bookings_headers() -> Dict[str, str]:
    headers = {"cal-api-version": BOOKINGS_API_VERSION}
    key = get_api_key()
    if key:
        headers["Authorization"] = f"Bearer {key}"
    return headers


# --------------------------------------------------------------------------
# Public client API (used by routes/booking.py)
# --------------------------------------------------------------------------
def get_slots(record_id: str, date: Optional[str] = None,
              time_zone: str = TIME_ZONE_DEFAULT,
              event_type_id: Optional[int] = None) -> Dict[str, Any]:
    """Slots-first step (voice-stack §2a). Returns {slots:[...], mock:bool}.

    Live: GET /v2/slots?eventTypeId&start&end (hdr 2024-09-04).
    Mock/keyless/any-error: 24 seeded slots. Always marks browsed server-side.
    """
    etid = get_event_type_id(event_type_id)
    seeded = seed_slots(etid)

    if is_mock() or not get_api_key():
        mark_slots_browsed(record_id, seeded)
        return {"record_id": record_id, "slots": seeded,
                "count": len(seeded), "mock": True}

    day = (date or "").strip() or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    qs = _urlparse.urlencode({
        "eventTypeId": etid, "start": day, "end": day,
        "timeZone": time_zone or TIME_ZONE_DEFAULT,
    })
    status, data = _http_json("GET", f"{CAL_BASE}/v2/slots?{qs}",
                              _slots_headers())
    if status != 200 or not isinstance(data, dict):
        mark_slots_browsed(record_id, seeded)  # fail-open to seed, never 500
        out = {"record_id": record_id, "slots": seeded,
               "count": len(seeded), "mock": True, "fallback": "seed"}
        if status == 409:
            out["nearest"] = nearest_slots(day, seeded)
        return out

    slots: List[Dict[str, Any]] = []
    payload = data.get("data", data)
    if isinstance(payload, dict):
        for _day, entries in payload.items():
            for e in entries if isinstance(entries, list) else []:
                start = e.get("time") or e.get("start") if isinstance(e, dict) else e
                norm = normalize_slot_utc(start)
                if norm:
                    slots.append({"start_utc": norm, "clinic": "Cal.com",
                                  "eventTypeId": etid})
    if not slots:  # empty day -> seed so demo never dead-ends
        mark_slots_browsed(record_id, seeded)
        return {"record_id": record_id, "slots": seeded,
                "count": len(seeded), "mock": True, "fallback": "seed"}
    mark_slots_browsed(record_id, slots)
    return {"record_id": record_id, "slots": slots,
            "count": len(slots), "mock": False}


def reserve_slot(start_utc: str, event_type_id: Optional[int] = None,
                 duration_min: int = 30,
                 hold_min: int = 5) -> Dict[str, Any]:
    """Optional short hold POST /v2/slots/reservations (voice-stack §2a/§4).

    Mock/keyless: returns a fake reservation id. Best-effort live; failure
    returns {reserved: False} — booking still proceeds to confirm step.
    """
    etid = get_event_type_id(event_type_id)
    if is_mock() or not get_api_key():
        return {"reserved": True, "mock": True,
                "reservationId": f"mock-rsv-{uuid.uuid4().hex[:8]}"}
    status, data = _http_json(
        "POST", f"{CAL_BASE}/v2/slots/reservations", _slots_headers(), {
            "eventTypeId": etid, "slotStart": start_utc,
            "slotDuration": duration_min, "reservationDuration": hold_min,
        })
    if status in (200, 201) and isinstance(data, dict):
        data = dict(data)
        data.update({"reserved": True, "mock": False})
        return data
    return {"reserved": False, "mock": False, "http_status": status}


def create_booking(record_id: str, start_utc: str,
                  attendee: Dict[str, Any],
                  event_type_id: Optional[int] = None,
                  phone_raw: Optional[str] = None,
                  name: Optional[str] = None,
                  language: str = "hi") -> Dict[str, Any]:
    """Reserve -> book (voice-stack §2b). Enforces slots-first + idempotency.

    Returns one of:
      {status 409-style: ok False, error doublemove...} shapes:
      - {"ok": False, "error": "slot_not_browsed", "nearest": [...]} (400 upstream)
      - {"ok": True, "booking_ref", "cal_uid", "status": "booked",
         "duplicate": bool, "mock": bool}
      - {"ok": False, "error": "slot_taken", "nearest": [...]} (409 upstream)
    Never raises.
    """
    etid = get_event_type_id(event_type_id)
    slot = normalize_slot_utc(start_utc)
    if not slot:
        return {"ok": False, "error": "bad_start_utc"}
    if not is_browsed(record_id, slot):
        # Freeze §5: confirm ONLY a start_utc returned by slots/check.
        return {"ok": False, "error": "slot_not_browsed",
                "nearest": nearest_slots(slot, seed_slots(etid))}

    phone = normalize_phone_e164(
        phone_raw or (attendee or {}).get("phoneNumber") or "")
    if not phone:
        return {"ok": False, "error": "bad_phone"}
    key = idempotency_key(phone, slot, etid)
    existing = find_by_idempotency(key)
    if existing and existing.get("cal_uid"):
        # Freeze §3: double-book attempt -> existing booking_ref, no 2nd row.
        return {"ok": True, "booking_ref": existing.get("booking_ref"),
                "cal_uid": existing.get("cal_uid"), "status": BOOKING_STATUS_BOOKED,
                "duplicate": True, "mock": bool(existing.get("mock", True))}

    ref = booking_ref_for(record_id)

    if is_mock() or not get_api_key():
        cal_uid = f"mock-{ref}"
        upsert_record(record_id, phone_e164=phone, slot_utc=slot,
                      event_type_id=etid, idempotency_key=key,
                      booking_ref=ref, cal_uid=cal_uid,
                      status=BOOKING_STATUS_BOOKED, mock=True)
        return {"ok": True, "booking_ref": ref, "cal_uid": cal_uid,
                "status": BOOKING_STATUS_BOOKED, "duplicate": False,
                "mock": True}

    payload = {
        "start": slot,
        "eventTypeId": etid,
        "attendee": {
            "name": name or attendee.get("name") or "CareSetu Patient",
            "timeZone": attendee.get("timeZone") or TIME_ZONE_DEFAULT,
            "phoneNumber": phone,
            "language": attendee.get("language") or language or "hi",
            **({"email": attendee["email"]} if attendee.get("email") else {}),
        },
        "location": {"type": "phone"},
        "metadata": {"source": "caresetu-voice-hi", "transcript_id": record_id},
        "lengthInMinutes": int(attendee.get("lengthInMinutes") or 30),
    }
    status, data = _http_json("POST", f"{CAL_BASE}/v2/bookings",
                              _bookings_headers(), payload)
    if status in (200, 201) and isinstance(data, dict):
        d = data.get("data", data) if isinstance(data, dict) else {}
        cal_uid = str(d.get("uid") or d.get("id") or f"cal-{ref}")
        upsert_record(record_id, phone_e164=phone, slot_utc=slot,
                      event_type_id=etid, idempotency_key=key,
                      booking_ref=ref, cal_uid=cal_uid,
                      status=BOOKING_STATUS_BOOKED, mock=False)
        return {"ok": True, "booking_ref": ref, "cal_uid": cal_uid,
                "status": BOOKING_STATUS_BOOKED, "duplicate": False,
                "mock": False}
    if status == 409:
        # Freeze §5 + voice-stack §4: re-GET slots, offer nearest 3.
        fresh = get_slots(record_id, slot[:10], TIME_ZONE_DEFAULT, etid)
        return {"ok": False, "error": "slot_taken",
                "nearest": nearest_slots(slot, fresh.get("slots", []))}
    return {"ok": False, "error": "cal_unreachable",
            "nearest": nearest_slots(slot, seed_slots(etid)),
            "http_status": status}
