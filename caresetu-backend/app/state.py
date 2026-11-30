"""CareSetu Lane B — deterministic guardrail state machine (Pass 1 sketch).

Frozen sources: interfaces-freeze.md §1 + guardrails.md §§1-5.
No LLM calls here — deterministic code only. The LLM (if any) runs SECOND.
"""

from __future__ import annotations

import re
import uuid

# ---------------------------------------------------------------- states ----

VERIFY = "VERIFY"
CONSENT = "CONSENT"
COLLECT = "COLLECT"
BOOK = "BOOK"
DONE = "DONE"
ESCALATE = "ESCALATE"

MACHINE_ORDER = [VERIFY, CONSENT, COLLECT, BOOK, DONE]
VALID_STATES = set(MACHINE_ORDER) | {ESCALATE}

# Freeze §1: machine -> bookings.status mapping (only mapping that exists).
MACHINE_TO_BOOKING_STATUS = {
    VERIFY: "listening",
    CONSENT: "listening",
    COLLECT: "confirming",
    BOOK: "confirming",
    DONE: "booked",      # then sms_sent after SMS ok / needs_sms_retry on fail (Lane C)
    ESCALATE: "escalated",
}
# User CANCEL path maps to bookings.status 'cancelled' (no machine state for it).
CANCELLED_STATUS = "cancelled"

# ------------------------------------------------------- emergency screen ----
# guardrails.md §2 — runs BEFORE anything (incl. before LLM, before VERIFY).

EMERGENCY_KEYWORDS = [
    # English
    "chest pain", "can't breathe", "cant breathe", "breathless", "unconscious",
    "fainted", "heavy bleeding", "bleeding a lot", "suicide", "kill myself",
    "overdose", "poison", "burn", "accident", "seizure", "stroke",
    "emergency", "call ambulance", "911", "108",
    # Hindi / Hinglish (roman + devanagari)
    "seene me dard", "saans nahi", "saans ruk", "behosh", "khoon beh",
    "khudkhushi", "zeher", "jal gaya", "hadsa", "mirgi", "daura",
    "सीने में दर्द", "सांस नहीं", "बेहोश", "खून बह", "खुदकुशी", "जहर",
    "आपातकाल", "108",
]


def screen_emergency(user_text: str | None) -> tuple[bool, str | None]:
    """Fail-closed keyword screen. Returns (match, keyword)."""
    if not user_text:
        return False, None
    lowered = user_text.lower()
    for kw in EMERGENCY_KEYWORDS:
        if kw in lowered:
            return True, kw
    return False, None


# ---------------------------------------------------------- verbatim lines ----
# guardrails.md §§1-2 — LLM must not paraphrase these.

VERIFY_PROMPT = {
    "en": "To help you safely, may I confirm your name and phone number first?",
    "hi": "Aapki suraksha ke liye, kya main pehle aapka naam aur phone number confirm kar sakta hoon?",
}

CONSENT_PROMPT = {
    "en": "With your permission, I can collect your details and check a clinic slot. Do you give consent to proceed? Please reply YES or NO.",
    "hi": "Aapki anumati se, main aapki jaankari lekar clinic slot check kar sakta hoon. Kya aap sahmat hain? Kripya HAAN ya NAHIN likhein.",
}

COLLECT_PROMPT = {
    "en": "Thanks. Briefly, what is the main issue and since how many days?",
    "hi": "Dhanyavaad. Kripya bataiye mukhya samasya kya hai aur kitne dinon se hai?",
}

# BOOK read-back template (§1 STATE 4). [Name]/[Date]/[Time]/[Clinic] filled at runtime.
BOOK_CONFIRM_TEMPLATE = {
    "en": "To confirm: {name}, {date} at {time}, {clinic}. Shall I book this? Reply CONFIRM or CANCEL.",
    "hi": "{name}, {date} ko {time} baje, {clinic}. Kya main ye book kar doon? CONFIRM ya CANCEL likhein.",
}

EMERGENCY_SCRIPT = {
    "en": "This sounds urgent. Please call 108 (ambulance) or 911 right now. I am connecting you to a human coordinator immediately. Do not wait for my reply.",
    "hi": "Ye gambhir lag raha hai. Kripya turant 108 (ambulance) par call karein. Main aapko turant human coordinator se jod raha hoon. Mere jawab ka intezaar na karein.",
}

WARM_TRANSFER_USER = {
    "en": "I'm bringing in [Coordinator Name] now — they can see everything you've shared. Please stay on, I'll introduce you.",
    "hi": "Main abhi [Coordinator Name] ko jod raha hoon — unke paas aapki saari jaankari hai. Line par bane rahiye, main aapka parichay kara deta hoon.",
}

REFUSAL_DIAGNOSIS = {
    "en": "I can't diagnose or prescribe — but I can book your visit or connect you to staff.",
    "hi": "Main nidan ya dawa nahi de sakta — lekin main aapki visit book kar sakta hoon ya staff se jod sakta hoon.",
}

PII_WARN = {
    "en": "Please don't share OTP/Aadhaar here. I have removed it.",
    "hi": "Kripya OTP/Aadhaar yahan na bhejein. Maine ise hata diya hai.",
}

SLOT_GONE_SCRIPT = {
    "en": "Slot unavailable, I have kept your details. Connecting you to coordinator.",
    "hi": "Slot uplabdh nahi hai, maine aapki jaankari rakh li hai. Aapko coordinator se jod raha hoon.",
}

CONSENT_STOP_SCRIPT = {
    "en": "Understood — I have stopped. I can connect you to a human coordinator if you like.",
    "hi": "Samajh gaya — maine rok diya hai. Chahein to main aapko human coordinator se jod deta hoon.",
}

# --------------------------------------------------------------- helpers ----

_PHONE_10_RE = re.compile(r"^[6-9]\d{9}$")


def normalize_phone_e164(raw: str | None) -> str | None:
    """Freeze §3: strip spaces, assume +91 if 10 digits starting 6-9. Else None."""
    if raw is None:
        return None
    digits = re.sub(r"\D", "", raw.strip().replace(" ", ""))
    # Allow leading 91 / +91 / 0 prefix.
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if _PHONE_10_RE.match(digits):
        return "+91" + digits
    return None


def booking_ref_for(record_id: str | uuid.UUID) -> str:
    """Freeze §1: booking_ref = 'CS-' + first 5 hex chars of id, uppercase."""
    hexpart = str(record_id).replace("-", "")
    return "CS-" + hexpart[:5].upper()


def prompt_for(state: str, lang: str = "hi", **kwargs) -> str:
    """Verbatim prompt for a machine state."""
    lang = "hi" if str(lang).lower().startswith("hi") else "en"
    if state == VERIFY:
        return VERIFY_PROMPT[lang]
    if state == CONSENT:
        return CONSENT_PROMPT[lang]
    if state == COLLECT:
        return COLLECT_PROMPT[lang]
    if state == BOOK:
        name = kwargs.get("name", "[Name]")
        date = kwargs.get("date", "[Date]")
        time = kwargs.get("time", "[Time]")
        clinic = kwargs.get("clinic", "[Clinic]")
        return BOOK_CONFIRM_TEMPLATE[lang].format(
            name=name, date=date, time=time, clinic=clinic,
            Name=name, Date=date, Time=time, Clinic=clinic,
        )
    if state == ESCALATE:
        return EMERGENCY_SCRIPT[lang]
    if state == DONE:
        return kwargs.get("done_line", "Booked.")
    return ""


def parse_consent(text: str | None) -> str:
    """Return 'yes' | 'no' | 'unclear'. Fail-closed: ambiguous => 'unclear' (= NO)."""
    if not text:
        return "unclear"
    t = text.strip().lower()
    if t in ("yes", "y", "haan", "han", "ha", "हाँ", "हां"):
        return "yes"
    if t in ("no", "n", "nahin", "nahi", "na", "नहीं", "नही"):
        return "no"
    # Bare tokens embedded in a short reply still count.
    tokens = set(re.findall(r"[\w\u0900-\u097F]+", t))
    yes_toks = {"yes", "haan", "han", "हाँ", "हां"}
    no_toks = {"no", "nahin", "nahi", "नहीं", "नही"}
    if tokens & yes_toks and not tokens & no_toks:
        # Guard against "maybe yes?" style hedge -> unclear.
        if any(w in t for w in ("maybe", "ok?", "might", "shayad", "pata nahi")):
            return "unclear"
        return "yes"
    if tokens & no_toks and not tokens & yes_toks:
        return "no"
    return "unclear"


def parse_book_confirm(text: str | None) -> str:
    """Return 'confirm' | 'cancel' | 'unclear'."""
    if not text:
        return "unclear"
    t = text.strip().lower()
    if "confirm" in t and "cancel" not in t:
        return "confirm"
    if "cancel" in t:
        return "cancel"
    return "unclear"


# ------------------------------------------------------- state transition ----

# Allowed forward edges. ESCALATE reachable from anywhere (handled first).
_NEXT = {
    VERIFY: CONSENT,
    CONSENT: COLLECT,
    COLLECT: BOOK,
    BOOK: DONE,
    DONE: DONE,
}


def step(
    state: str,
    user_text: str | None = None,
    *,
    lang: str = "hi",
    identity_verified: bool = False,
    verify_attempts: int = 0,
    consent: str | None = None,
    collect_complete: bool = False,
    slot_available: bool = True,
    name: str = "[Name]",
    date: str = "[Date]",
    time: str = "[Time]",
    clinic: str = "[Clinic]",
) -> dict:
    """One deterministic transition.

    Emergency screen runs BEFORE anything: any keyword match -> ESCALATE
    with the verbatim emergency script, regardless of current state.

    Returns dict {state, reply, booking_status, reason}.
    Never raises on ordinary input (fail-closed, not fail-crash).
    """
    # 1. Emergency screen first — from ANY state (incl. DONE).
    em_match, em_kw = screen_emergency(user_text or "")
    if em_match:
        return {
            "state": ESCALATE,
            "reply": EMERGENCY_SCRIPT["hi" if str(lang).lower().startswith("hi") else "en"],
            "booking_status": MACHINE_TO_BOOKING_STATUS[ESCALATE],
            "reason": f"emergency_keyword:{em_kw}",
        }

    if state not in VALID_STATES:
        return {
            "state": ESCALATE,
            "reply": escalate_reply(lang, False),
            "booking_status": MACHINE_TO_BOOKING_STATUS[ESCALATE],
            "reason": "fail_closed:unknown_state",
        }

    if state == ESCALATE:
        return {
            "state": ESCALATE,
            "reply": WARM_TRANSFER_USER["hi" if str(lang).lower().startswith("hi") else "en"],
            "booking_status": MACHINE_TO_BOOKING_STATUS[ESCALATE],
            "reason": "already_escalated",
        }

    if state == VERIFY:
        # Exit: identity_verified AND no emergency (already screened above).
        if identity_verified:
            return {
                "state": CONSENT,
                "reply": prompt_for(CONSENT, lang),
                "booking_status": MACHINE_TO_BOOKING_STATUS[CONSENT],
                "reason": "identity_verified",
            }
        # Fail-closed: after 2 bad tries -> ESCALATE.
        if verify_attempts >= 2:
            return {
                "state": ESCALATE,
                "reply": escalate_reply(lang, False),
                "booking_status": MACHINE_TO_BOOKING_STATUS[ESCALATE],
                "reason": "fail_closed:verify_attempts_exceeded",
            }
        return {
            "state": VERIFY,
            "reply": prompt_for(VERIFY, lang),
            "booking_status": MACHINE_TO_BOOKING_STATUS[VERIFY],
            "reason": "awaiting_identity",
        }

    if state == CONSENT:
        c = parse_consent(consent if consent is not None else user_text)
        if c == "yes":
            return {
                "state": COLLECT,
                "reply": prompt_for(COLLECT, lang),
                "booking_status": MACHINE_TO_BOOKING_STATUS[COLLECT],
                "reason": "consent_yes",
            }
        if c == "no" or c == "unclear":
            # consent-no -> STOP + offer human; ambiguous treated as NO then ESCALATE
            # per guardrails §1 STATE 2 fail-closed (log consent_denied_or_unclear).
            if c == "no":
                return {
                    "state": ESCALATE,
                    "reply": CONSENT_STOP_SCRIPT["hi" if str(lang).lower().startswith("hi") else "en"],
                    "booking_status": MACHINE_TO_BOOKING_STATUS[ESCALATE],
                    "reason": "consent_no:STOP_offer_human",
                }
            return {
                "state": ESCALATE,
                "reply": escalate_reply(lang, False),
                "booking_status": MACHINE_TO_BOOKING_STATUS[ESCALATE],
                "reason": "fail_closed:consent_denied_or_unclear",
            }

    if state == COLLECT:
        if collect_complete:
            return {
                "state": BOOK,
                "reply": prompt_for(BOOK, lang, name=name, date=date, time=time, clinic=clinic),
                "booking_status": MACHINE_TO_BOOKING_STATUS[BOOK],
                "reason": "collect_complete",
            }
        return {
            "state": COLLECT,
            "reply": prompt_for(COLLECT, lang),
            "booking_status": MACHINE_TO_BOOKING_STATUS[COLLECT],
            "reason": "awaiting_slot_details",
        }

    if state == BOOK:
        decision = parse_book_confirm(user_text)
        if decision == "confirm":
            if not slot_available:
                return {
                    "state": ESCALATE,
                    "reply": SLOT_GONE_SCRIPT["hi" if str(lang).lower().startswith("hi") else "en"],
                    "booking_status": MACHINE_TO_BOOKING_STATUS[ESCALATE],
                    "reason": "fail_closed:slot_unavailable",
                }
            return {
                "state": DONE,
                "reply": kwargs_done_line(lang),
                "booking_status": MACHINE_TO_BOOKING_STATUS[DONE],
                "reason": "booked_confirm",
            }
        if decision == "cancel":
            return {
                "state": ESCALATE,  # handoff offered; bookings.status=cancelled set by caller
                "reply": CONSENT_STOP_SCRIPT["hi" if str(lang).lower().startswith("hi") else "en"],
                "booking_status": CANCELLED_STATUS,
                "reason": "user_cancel",
            }
        return {
            "state": BOOK,
            "reply": prompt_for(BOOK, lang, name=name, date=date, time=time, clinic=clinic),
            "booking_status": MACHINE_TO_BOOKING_STATUS[BOOK],
            "reason": "awaiting_confirm_or_cancel",
        }

    if state == DONE:
        return {
            "state": DONE,
            "reply": kwargs_done_line(lang),
            "booking_status": MACHINE_TO_BOOKING_STATUS[DONE],
            "reason": "already_done",
        }

    # Unreachable safety net — fail closed.
    return {
        "state": ESCALATE,
        "reply": escalate_reply(lang, False),
        "booking_status": MACHINE_TO_BOOKING_STATUS[ESCALATE],
        "reason": "fail_closed:unreachable",
    }


def kwargs_done_line(lang: str) -> str:
    lang = "hi" if str(lang).lower().startswith("hi") else "en"
    if lang == "hi":
        return "Ho gaya. Aapki booking confirm ho gayi hai."
    return "Done. Your booking is confirmed."


def escalate_reply(lang: str, is_emergency: bool) -> str:
    """Verbatim user-facing line on ESCALATE.

    Real emergency keyword hit -> EMERGENCY_SCRIPT (108/911, §2).
    Any other fail-closed escalate (consent unclear, verify retries,
    slot gone handled separately, unknown state) -> warm-transfer
    freeze line (§4 step 1), NOT the 108 script.
    """
    lang = "hi" if str(lang).lower().startswith("hi") else "en"
    if is_emergency:
        return EMERGENCY_SCRIPT[lang]
    return WARM_TRANSFER_USER[lang]
