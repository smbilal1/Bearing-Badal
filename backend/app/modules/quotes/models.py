"""Quote requests and their status history (DATABASE.md §3.3, FR-Q-*).

A quote copies the catalog values it was made for (snapshot_* and supplier_id), so history and
emails keep showing what was requested even after the catalog changes.
"""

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
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

QUOTE_STATUSES = ("requested", "quoted", "closed", "cancelled")
REPLY_CHANNELS = ("email", "whatsapp")


class QuoteRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "quote_requests"
    __table_args__ = (
        # FR-Q-4: a retried request returns the existing quote.
        UniqueConstraint("customer_id", "idempotency_key"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("channel IN ('app', 'whatsapp')", name="channel"),
        CheckConstraint("status IN ('requested', 'quoted', 'closed', 'cancelled')", name="status"),
        CheckConstraint("reply_via IN ('email', 'whatsapp')", name="reply_via"),
        Index("ix_quote_requests_customer_created", "customer_id", text("created_at DESC")),
        Index("ix_quote_requests_status_created", "status", text("created_at DESC")),
        Index("ix_quote_requests_supplier_created", "supplier_id", text("created_at DESC")),
        Index("ix_quote_requests_created_at", text("created_at DESC")),
    )

    reference: Mapped[str] = mapped_column(Text, unique=True)  # QR-000123
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"))
    option_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bearing_options.id", ondelete="RESTRICT"), index=True
    )
    # The option's supplier at request time, so supplier filters stay right if it changes.
    # None: the option had no supplier.
    supplier_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT")
    )
    quantity: Mapped[int]
    channel: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="requested")
    # Not available in that quantity when requested, and the customer asked us to order it
    # (changed 2026-10-25: needs the customer's explicit consent; previously set automatically).
    is_backorder: Mapped[bool] = mapped_column(server_default=false())
    # How the customer wants our reply, and where: the email or phone number at request time.
    reply_via: Mapped[str] = mapped_column(Text)
    reply_to: Mapped[str] = mapped_column(Text)
    customer_note: Mapped[str | None] = mapped_column(Text)  # FR-Q-8
    idempotency_key: Mapped[str] = mapped_column(Text)
    snapshot_bearing_number: Mapped[str] = mapped_column(Text)
    snapshot_brand: Mapped[str] = mapped_column(Text)
    snapshot_supplier: Mapped[str | None] = mapped_column(Text)
    snapshot_type: Mapped[str | None] = mapped_column(Text)
    quoted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class QuoteStatusHistory(Base):
    """One row per status change, including the initial 'requested' (from_status NULL)."""

    __tablename__ = "quote_status_history"
    __table_args__ = (Index("ix_quote_status_history_quote_created", "quote_id", "created_at"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    quote_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("quote_requests.id", ondelete="RESTRICT")
    )
    from_status: Mapped[str | None] = mapped_column(Text)
    to_status: Mapped[str] = mapped_column(Text)
    # NULL = the customer (creation); otherwise the admin or staff member who changed it.
    changed_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("admins.id", ondelete="RESTRICT")
    )
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
