import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, UniqueConstraint, text, true
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin

EMAIL_KINDS = ("to", "cc")


class Supplier(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Every bearing option links to exactly one supplier (FR-ADM-3, assumption Q6)."""

    __tablename__ = "suppliers"
    # Trigram index on a citext column needs the ::text cast (DATABASE.md §4).
    __table_args__ = (
        Index("ix_suppliers_name_trgm", text("(name::text) gin_trgm_ops"), postgresql_using="gin"),
    )

    name: Mapped[str] = mapped_column(CITEXT, unique=True)
    is_active: Mapped[bool] = mapped_column(server_default=true())
    notes: Mapped[str | None] = mapped_column(Text)  # admin-only


class SupplierEmail(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Where the supplier's quote email goes (FR-MAIL-5): one message To/Cc all active rows."""

    __tablename__ = "supplier_emails"
    __table_args__ = (
        UniqueConstraint("supplier_id", "email"),
        CheckConstraint("kind IN ('to', 'cc')", name="kind"),
    )

    supplier_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("suppliers.id", ondelete="RESTRICT"))
    email: Mapped[str] = mapped_column(CITEXT)
    kind: Mapped[str] = mapped_column(Text, server_default="to")
    is_active: Mapped[bool] = mapped_column(server_default=true())
