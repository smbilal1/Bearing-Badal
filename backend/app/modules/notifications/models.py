"""Transactional outbox: all outbound work, email now and WhatsApp from B5 (DATABASE.md §3.4,
ARCHITECTURE.md §4.4). Rows are written in the same transaction as the business change and
sent later by app/workers/outbox_worker.py."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin

OUTBOX_CHANNELS = ("email", "whatsapp")
OUTBOX_STATUSES = ("pending", "sending", "sent", "failed")
KIND_QUOTE_INTERNAL = "quote_internal"
KIND_QUOTE_SUPPLIER = "quote_supplier"  # no longer created (2026-10-25); old rows keep it
KIND_SIGNUP_CODE = "signup_code"  # holds a live code: never show these rows to admins
KIND_ADMIN_PASSWORD_RESET = "admin_password_reset"  # noqa: S105 (holds a live link: never show)


class OutboxMessage(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "outbox"
    __table_args__ = (
        CheckConstraint("channel IN ('email', 'whatsapp')", name="channel"),
        CheckConstraint("status IN ('pending', 'sending', 'sent', 'failed')", name="status"),
        # At most one email of each kind per quote; blocks duplicates.
        Index(
            "uq_outbox_quote_id_kind",
            "quote_id",
            "kind",
            unique=True,
            postgresql_where=text("quote_id IS NOT NULL"),
        ),
        # The worker's claim query.
        Index(
            "ix_outbox_due",
            "next_attempt_at",
            postgresql_where=text("status IN ('pending', 'sending')"),
        ),
    )

    channel: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    quote_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("quote_requests.id", ondelete="RESTRICT")
    )
    # Rendered at creation, so later template changes do not alter history.
    # Email: {to: [...], cc: [...], subject, body_text, body_html}.
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    attempts: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    next_attempt_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    # Lease while 'sending'; an expired lease means the worker died and the row is reclaimed.
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)  # shown to admins (FR-ADM-7)
    provider_message_id: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
