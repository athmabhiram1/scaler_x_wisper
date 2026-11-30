"""Lane A: bookings + audit_events per freeze §3 / build-plan §3.

Idempotency: UNIQUE(phone_e164, slot_utc, event_type_id). Double-book attempt
returns the existing booking_ref — never a second row.
"""
import uuid
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import declarative_base

Base = declarative_base()

BOOKING_STATUSES = (
    "listening",
    "confirming",
    "booked",
    "sms_sent",
    "needs_sms_retry",
    "escalated",
    "cancelled",
)


def _uuid_column():
    # Portable UUID PK: native UUID on Postgres, CHAR(36) elsewhere (sqlite tests).
    try:
        return Column(
            PG_UUID(as_uuid=True),
            primary_key=True,
            default=uuid.uuid4,
        )
    except Exception:  # pragma: no cover
        return Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))


class Booking(Base):
    __tablename__ = "bookings"

    id = _uuid_column()
    phone = Column(String(15), nullable=False)
    phone_e164 = Column(String(20), nullable=False, default="")
    lang = Column(String(5), nullable=False, default="hi")
    name = Column(Text, nullable=True)
    transcript = Column(Text, nullable=True)
    slot_utc = Column(DateTime(timezone=True), nullable=True)
    clinic = Column(Text, nullable=False, default="Seed Clinic")
    cal_uid = Column(Text, nullable=True)
    cal_event_id = Column(Integer, nullable=True)
    event_type_id = Column(Text, nullable=True)
    sms_sid = Column(Text, nullable=True)
    sms_status = Column(Text, nullable=False, default="pending")
    status = Column(String(20), nullable=False, default="listening")
    consent = Column(Text, nullable=False, default="pending")
    idempotency_key = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint(
            "status IN ('listening','confirming','booked','sms_sent',"
            "'needs_sms_retry','escalated','cancelled')",
            name="bookings_status_check",
        ),
        UniqueConstraint(
            "phone_e164", "slot_utc", "event_type_id",
            name="uq_booking_phone_slot_event",
        ),
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    record_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("bookings.id"),
        nullable=True,
    )
    ts_utc = Column(DateTime(timezone=True), server_default=func.now())
    state = Column(Text, nullable=True)
    actor = Column(Text, nullable=True)
    user_text_hash = Column(Text, nullable=True)
    emergency_match = Column(Boolean, nullable=False, default=False)
    consent = Column(Text, nullable=True)
    guardrail = Column(Text, nullable=True)
    guardrail_verdict = Column(Text, nullable=True)
    booking_id = Column(Text, nullable=True)
    handoff_to = Column(Text, nullable=True)
    trace_id = Column(Text, nullable=True)
