import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Text, Uuid, true
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin

ADMIN_ROLES = ("admin", "staff")


class Admin(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Staff accounts for the admin panel; separate from customers (FR-AUTH-7)."""

    __tablename__ = "admins"
    __table_args__ = (CheckConstraint("role IN ('admin', 'staff')", name="role"),)

    email: Mapped[str] = mapped_column(CITEXT, unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    full_name: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text, server_default="admin")
    is_active: Mapped[bool] = mapped_column(server_default=true())
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuthSession(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """One access + refresh token pair. Rotation inserts a new row in the same family.

    Tokens are opaque; only HMAC-SHA256(pepper, token) is stored (DATABASE.md §3.1).
    """

    __tablename__ = "auth_sessions"
    __table_args__ = (
        CheckConstraint("(customer_id IS NULL) <> (admin_id IS NULL)", name="one_principal"),
    )

    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), index=True
    )
    admin_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("admins.id", ondelete="RESTRICT"), index=True
    )
    family_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    access_token_hash: Mapped[str] = mapped_column(Text, unique=True)
    access_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    refresh_token_hash: Mapped[str] = mapped_column(Text, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    device_label: Mapped[str | None] = mapped_column(Text)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replaced_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("auth_sessions.id", ondelete="RESTRICT")
    )


class AdminPasswordReset(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """A "forgot password" link emailed to an admin. Only HMAC-SHA256(pepper, token) is stored,
    so the link cannot be rebuilt from the database. One-time: used_at is set when the password
    is changed, and on every older open link when a new one is requested."""

    __tablename__ = "admin_password_resets"

    admin_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("admins.id", ondelete="RESTRICT"), index=True
    )
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    requested_ip: Mapped[str | None] = mapped_column(Text)
