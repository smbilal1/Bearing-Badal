"""Catalog tables (DATABASE.md §3.2, §3.6). Stock is NOT here: it lives in
app/modules/catalog/stock_models.py, which customer-facing code may not import (BR-1)."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import CITEXT, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin

IMPORT_STATUSES = ("previewed", "applied", "failed", "reverted")


# Trigram index on a citext column needs the ::text cast (DATABASE.md §4).
def _name_trgm_index(table: str) -> Index:
    return Index(f"ix_{table}_name_trgm", text("(name::text) gin_trgm_ops"), postgresql_using="gin")


class Brand(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "brands"
    __table_args__ = (_name_trgm_index("brands"),)

    name: Mapped[str] = mapped_column(CITEXT, unique=True)
    is_active: Mapped[bool] = mapped_column(server_default=true())


class Bearing(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A bearing number. Groups the options a customer picks from (FR-CAT-3)."""

    __tablename__ = "bearings"
    __table_args__ = (
        # Prefix search (LIKE 'term%') under a non-C collation, and trigram similarity.
        Index(
            "ix_bearings_number_normalized_prefix",
            "number_normalized",
            postgresql_ops={"number_normalized": "text_pattern_ops"},
        ),
        Index(
            "ix_bearings_number_normalized_trgm",
            "number_normalized",
            postgresql_using="gin",
            postgresql_ops={"number_normalized": "gin_trgm_ops"},
        ),
    )

    number: Mapped[str] = mapped_column(Text)  # as displayed, e.g. "6205-2RS"
    # normalize_bearing_number(number); the only column search matches on.
    number_normalized: Mapped[str] = mapped_column(Text, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(server_default=true())


class BearingOption(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One variant of a bearing number: brand + supplier + type. The supplier is optional
    (changed 2026-11-25: the stock list has none); it is internal and never shown to customers.

    Deliberately has no relationship to OptionStock, so nothing can lazy-load stock from here.
    """

    __tablename__ = "bearing_options"
    __table_args__ = (
        # No duplicate options. Also serves lookups by bearing_id (leading column).
        Index(
            "uq_bearing_options_natural_key",
            "bearing_id",
            "brand_id",
            "supplier_id",
            text("coalesce(type, '')"),
            unique=True,
            # A missing supplier counts as one value, so re-importing cannot duplicate options.
            postgresql_nulls_not_distinct=True,
        ),
        Index("ix_bearing_options_city", "city"),
    )

    bearing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bearings.id", ondelete="RESTRICT"))
    brand_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("brands.id", ondelete="RESTRICT"), index=True
    )
    supplier_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"), index=True
    )
    type: Mapped[str | None] = mapped_column(Text)  # e.g. "2RS", "ZZ", "open"
    supplier_part_no: Mapped[str | None] = mapped_column(Text)
    # Where this bearing is offered, e.g. "Lahore" (customer city filter, added 2026-10-27).
    # Stored cleaned by normalize_city; citext so the filter ignores case.
    city: Mapped[str | None] = mapped_column(CITEXT)
    is_active: Mapped[bool] = mapped_column(server_default=true())


class CatalogImport(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """One CSV/Excel upload: previewed, then applied, and revertible (FR-ADM-2, NFR-7).

    `rows` holds the parsed file so apply does not need a re-upload; `snapshot` holds the values
    the apply replaced, so revert can restore them.
    """

    __tablename__ = "catalog_imports"
    __table_args__ = (
        CheckConstraint("status IN ('previewed', 'applied', 'failed', 'reverted')", name="status"),
        Index("ix_catalog_imports_status_applied_at", "status", "applied_at"),
    )

    admin_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("admins.id", ondelete="RESTRICT"))
    filename: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="previewed")
    rows_total: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rows_ok: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    rows_error: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    summary: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    error_report: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb")
    )
    rows: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reverted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
