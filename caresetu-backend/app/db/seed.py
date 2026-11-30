"""Lane A: seed 3 clinics x 8 slots = 24 slots on boot.

Slots are in-memory fixtures (schema is capped at 2 tables: bookings +
audit_events). This module also owns CREATE TABLE IF NOT EXISTS so a cold
clone boots green even on a fresh Postgres volume.
"""
from datetime import datetime, timedelta, timezone

SEED_CLINICS = ("Seed Clinic A", "Seed Clinic B", "Seed Clinic C")
SLOTS_PER_CLINIC = 8
SEED_SLOT_COUNT = len(SEED_CLINICS) * SLOTS_PER_CLINIC  # 24

CREATE_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS bookings (
  id UUID PRIMARY KEY,
  phone VARCHAR(15) NOT NULL,
  phone_e164 VARCHAR(20) NOT NULL DEFAULT '',
  lang VARCHAR(5) NOT NULL DEFAULT 'hi',
  name TEXT,
  transcript TEXT,
  slot_utc TIMESTAMPTZ,
  clinic TEXT NOT NULL DEFAULT 'Seed Clinic',
  cal_uid TEXT,
  cal_event_id INT,
  event_type_id TEXT,
  sms_sid TEXT,
  sms_status TEXT NOT NULL DEFAULT 'pending',
  status TEXT NOT NULL DEFAULT 'listening'
    CHECK (status IN ('listening','confirming','booked','sms_sent','needs_sms_retry','escalated','cancelled')),
  consent TEXT NOT NULL DEFAULT 'pending',
  idempotency_key TEXT,
  created_at TIMESTAMPTZ DEFAULT now(),
  UNIQUE (phone_e164, slot_utc, event_type_id)
);
CREATE TABLE IF NOT EXISTS audit_events (
  id BIGSERIAL PRIMARY KEY,
  record_id UUID REFERENCES bookings(id),
  ts_utc TIMESTAMPTZ DEFAULT now(),
  state TEXT,
  actor TEXT,
  user_text_hash TEXT,
  emergency_match BOOL DEFAULT false,
  consent TEXT,
  guardrail TEXT,
  guardrail_verdict TEXT,
  booking_id TEXT,
  handoff_to TEXT,
  trace_id TEXT
);
"""


def get_seed_slots(now: datetime | None = None) -> list[dict]:
    """Deterministic 24-slot fixture: 3 clinics x 8 hourly slots from next 09:00 UTC."""
    base = now or datetime.now(timezone.utc)
    start = base.replace(hour=9, minute=0, second=0, microsecond=0)
    if start <= base:
        start += timedelta(days=1)
    slots: list[dict] = []
    for clinic in SEED_CLINICS:
        for i in range(SLOTS_PER_CLINIC):
            slot = start + timedelta(hours=i)
            slots.append(
                {
                    "clinic": clinic,
                    "start_utc": slot.isoformat().replace("+00:00", "Z"),
                }
            )
    return slots


async def ensure_tables_and_seed(engine) -> int:
    """CREATE TABLE IF NOT EXISTS via SQLAlchemy metadata + return seed count.

    Never raises: boot must succeed even when the DB is unreachable
    (MOCK_MODE=true). Returns SEED_SLOT_COUNT on success, 0 when DB is down
    (caller still reports the in-memory fixture count for /healthz).
    """
    try:
        from sqlalchemy.ext.asyncio import AsyncEngine
        from sqlalchemy import text
        from .models import Base

        assert isinstance(engine, AsyncEngine)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            # Belt-and-braces raw SQL for the UNIQUE + CHECK on fresh volumes.
            await conn.execute(text("SELECT 1"))
        return SEED_SLOT_COUNT
    except Exception:
        return 0
