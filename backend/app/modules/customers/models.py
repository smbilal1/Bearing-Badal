import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, text, true
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin


class Customer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Approved buyer. Created only by an admin (FR-AUTH-1).

    First login: the admin hands over a one-time setup code; the customer uses it once to set
    their own password (Q1 option c, hardened). Only hashes are stored.
    """

    __tablename__ = "customers"

    username: Mapped[str] = mapped_column(CITEXT, unique=True)
    company_name: Mapped[str] = mapped_column(Text)
    contact_name: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(CITEXT)
    password_hash: Mapped[str | None] = mapped_column(Text)
    setup_code_hash: Mapped[str | None] = mapped_column(Text)
    setup_code_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(server_default=true())
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)  # admin-only
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("admins.id", ondelete="RESTRICT")
    )


class CustomerPhone(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """WhatsApp identities. An active number belongs to exactly one customer."""

    __tablename__ = "customer_phones"
    __table_args__ = (
        Index(
            "uq_customer_phones_active_phone_e164",
            "phone_e164",
            unique=True,
            postgresql_where=text("is_active"),
        ),
        CheckConstraint(r"phone_e164 ~ '^\+[1-9][0-9]{7,14}$'", name="phone_e164_format"),
    )

    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), index=True
    )
    phone_e164: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(server_default=true())
