"""Lane A: env loading only. ALL secrets optional — missing key never crashes boot.

MOCK_MODE rule (freeze §2): explicit MOCK_MODE env wins when set to a
recognised truthy/falsy value; otherwise MOCK_MODE=true when any integration
key is absent, false only when all keys are present.
"""
import os


def _get(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def _parse_bool_raw(value: str) -> bool | None:
    v = value.strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    return None


REQUIRED_KEYS_FOR_LIVE = (
    "CAL_API_KEY",
    "CAL_EVENT_TYPE_ID",
    "CAL_WEBHOOK_SECRET",
    "DEEPGRAM_API_KEY",
    "TWILIO_ACCOUNT_SID",
    "TWILIO_AUTH_TOKEN",
    "TWILIO_FROM_NUMBER",
    "OPERATOR_TOKEN",
)

PUBLIC_BASE_URL = _get("PUBLIC_BASE_URL", "")
DATABASE_URL = _get(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@db:5432/caresetu",
)
CAL_API_KEY = _get(
    "CAL_API_KEY"
)
CAL_EVENT_TYPE_ID = _get("CAL_EVENT_TYPE_ID")
CAL_WEBHOOK_SECRET = _get("CAL_WEBHOOK_SECRET")
DEEPGRAM_API_KEY = _get(
    "DEEPGRAM_API_KEY"
)
TWILIO_ACCOUNT_SID = _get("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = _get("TWILIO_AUTH_TOKEN")
TWILIO_FROM_NUMBER = _get("TWILIO_FROM_NUMBER")
OPERATOR_TOKEN = _get("OPERATOR_TOKEN")

_explicit_mock = _parse_bool_raw(_get("MOCK_MODE"))
if _explicit_mock is not None:
    MOCK_MODE = _explicit_mock
else:
    MOCK_MODE = any(not _get(k).strip() for k in REQUIRED_KEYS_FOR_LIVE)
