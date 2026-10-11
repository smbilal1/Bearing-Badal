"""Availability checks (DATABASE.md §3.3, FR-AV-5). Admin-only analytics and the anti-probing
record (FR-AV-4); a customer only ever sees their own result as Yes/No."""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

CHANNELS = ("app", "whatsapp")
CHECK_SOURCES = ("check", "quote")


class AvailabilityCheck(Base):
    __tablename__ = "availability_checks"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("channel IN ('app', 'whatsapp')", name="channel"),
        CheckConstraint("source IN ('check', 'quote')", name="source"),
        # Probing detection per customer and option; retention by date.
        Index(
            "ix_availability_checks_customer_option_created",
            "customer_id",
            "option_id",
            text("created_at DESC"),
        ),
        Index("ix_availability_checks_created_at", "created_at"),
    )

    # High volume: a bigint is cheaper than a uuid here.
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"))
    option_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bearing_options.id", ondelete="RESTRICT")
    )
    quantity: Mapped[int]
    is_available: Mapped[bool]
    channel: Mapped[str] = mapped_column(Text)
    # 'quote' = the server-side re-check when a quote is created (FR-Q-2).
    source: Mapped[str] = mapped_column(Text, server_default="check")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
