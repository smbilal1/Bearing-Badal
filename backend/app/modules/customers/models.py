import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Text, text, true
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin

E164_CHECK = r"phone_e164 ~ '^\+[1-9][0-9]{7,14}$'"


class Customer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A buyer. Logs in with email + password.

    Two ways in:
    - Self sign-up: email verified by a one-time code, then a trial (trial_ends_at) until an
      admin approves the account (approved_at). An unapproved account is blocked once the
      trial ends. See app/modules/customers/access.py for the rule.
    - Created by an admin: approved at once; the admin hands over a one-time setup code that
      the customer uses to choose a password (Q1 option c, hardened).
    Only hashes are stored.
    """

    __tablename__ = "customers"
    __table_args__ = (CheckConstraint(E164_CHECK, name="phone_e164_format"),)

    email: Mapped[str] = mapped_column(CITEXT, unique=True)  # login
    phone_e164: Mapped[str | None] = mapped_column(Text)  # contact; not verified
    company_name: Mapped[str | None] = mapped_column(Text)
    contact_name: Mapped[str | None] = mapped_column(Text)
    password_hash: Mapped[str | None] = mapped_column(Text)
    setup_code_hash: Mapped[str | None] = mapped_column(Text)
    setup_code_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    trial_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("admins.id", ondelete="RESTRICT")
    )
    is_active: Mapped[bool] = mapped_column(server_default=true())
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)  # admin-only
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("admins.id", ondelete="RESTRICT")
    )  # null for self sign-up


class PendingSignup(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A sign-up waiting for its email code. The customer row is created only once the code is
    verified, so abandoned sign-ups never become accounts. One row per email: signing up again
    replaces the details and the code."""

    __tablename__ = "pending_signups"
    __table_args__ = (
        CheckConstraint(E164_CHECK, name="phone_e164_format"),
        Index("ix_pending_signups_code_expires_at", "code_expires_at"),
    )

    email: Mapped[str] = mapped_column(CITEXT, unique=True)
    phone_e164: Mapped[str] = mapped_column(Text)
    password_hash: Mapped[str] = mapped_column(Text)  # argon2, computed at sign-up
    code_hash: Mapped[str] = mapped_column(Text)  # HMAC of the 6-digit code
    code_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, server_default=text("0"))  # wrong codes
    last_sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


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
        CheckConstraint(E164_CHECK, name="phone_e164_format"),
    )

    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), index=True
    )
    phone_e164: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(server_default=true())
