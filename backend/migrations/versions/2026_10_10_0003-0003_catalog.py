"""Catalog: brands, suppliers, supplier_emails, bearings, bearing_options, option_stock,
catalog_imports (DATABASE.md section 9, step 3).

Revision ID: 0003
Revises: 0002
Create Date: 2026-10-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _id() -> sa.Column[sa.Uuid]:
    return sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False)


def _ts(name: str) -> sa.Column[sa.DateTime]:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _active() -> sa.Column[sa.Boolean]:
    return sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False)


def _fk(table: str, column: str, target: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=f"fk_{table}_{column}_{target}", ondelete="RESTRICT"
    )


def upgrade() -> None:
    op.create_table(
        "brands",
        _id(),
        sa.Column("name", postgresql.CITEXT(), nullable=False),
        _active(),
        _ts("created_at"),
        _ts("updated_at"),
        sa.PrimaryKeyConstraint("id", name="pk_brands"),
        sa.UniqueConstraint("name", name="uq_brands_name"),
    )

    op.create_table(
        "suppliers",
        _id(),
        sa.Column("name", postgresql.CITEXT(), nullable=False),
        _active(),
        sa.Column("notes", sa.Text(), nullable=True),
        _ts("created_at"),
        _ts("updated_at"),
        sa.PrimaryKeyConstraint("id", name="pk_suppliers"),
        sa.UniqueConstraint("name", name="uq_suppliers_name"),
    )

    op.create_table(
        "supplier_emails",
        _id(),
        sa.Column("supplier_id", sa.Uuid(), nullable=False),
        sa.Column("email", postgresql.CITEXT(), nullable=False),
        sa.Column("kind", sa.Text(), server_default="to", nullable=False),
        _active(),
        _ts("created_at"),
        sa.PrimaryKeyConstraint("id", name="pk_supplier_emails"),
        sa.UniqueConstraint("supplier_id", "email", name="uq_supplier_emails_supplier_id_email"),
        sa.CheckConstraint("kind IN ('to', 'cc')", name="kind"),
        _fk("supplier_emails", "supplier_id", "suppliers"),
    )

    op.create_table(
        "bearings",
        _id(),
        sa.Column("number", sa.Text(), nullable=False),
        sa.Column("number_normalized", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        _active(),
        _ts("created_at"),
        _ts("updated_at"),
        sa.PrimaryKeyConstraint("id", name="pk_bearings"),
        sa.UniqueConstraint("number_normalized", name="uq_bearings_number_normalized"),
    )

    op.create_table(
        "bearing_options",
        _id(),
        sa.Column("bearing_id", sa.Uuid(), nullable=False),
        sa.Column("brand_id", sa.Uuid(), nullable=False),
        sa.Column("supplier_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.Text(), nullable=True),
        sa.Column("supplier_part_no", sa.Text(), nullable=True),
        _active(),
        _ts("created_at"),
        _ts("updated_at"),
        sa.PrimaryKeyConstraint("id", name="pk_bearing_options"),
        _fk("bearing_options", "bearing_id", "bearings"),
        _fk("bearing_options", "brand_id", "brands"),
        _fk("bearing_options", "supplier_id", "suppliers"),
    )
    # No duplicate options; the leading bearing_id also serves lookups by bearing.
    op.create_index(
        "uq_bearing_options_natural_key",
        "bearing_options",
        ["bearing_id", "brand_id", "supplier_id", sa.text("coalesce(type, '')")],
        unique=True,
    )
    op.create_index("ix_bearing_options_brand_id", "bearing_options", ["brand_id"])
    op.create_index("ix_bearing_options_supplier_id", "bearing_options", ["supplier_id"])

    # Stock is kept apart from the option row (BR-1, DATABASE.md §1 principle 1).
    op.create_table(
        "option_stock",
        sa.Column("option_id", sa.Uuid(), nullable=False),
        sa.Column("qty", sa.Integer(), server_default=sa.text("0"), nullable=False),
        _ts("updated_at"),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint("option_id", name="pk_option_stock"),
        sa.CheckConstraint("qty >= 0", name="qty_not_negative"),
        _fk("option_stock", "option_id", "bearing_options"),
        _fk("option_stock", "updated_by", "admins"),
    )

    op.create_table(
        "catalog_imports",
        _id(),
        sa.Column("admin_id", sa.Uuid(), nullable=False),
        sa.Column("filename", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="previewed", nullable=False),
        sa.Column("rows_total", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("rows_ok", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("rows_error", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "summary", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False
        ),
        sa.Column(
            "error_report",
            postgresql.JSONB(),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("rows", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("snapshot", postgresql.JSONB(), nullable=True),
        _ts("created_at"),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reverted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_catalog_imports"),
        sa.CheckConstraint(
            "status IN ('previewed', 'applied', 'failed', 'reverted')",
            name="status",
        ),
        _fk("catalog_imports", "admin_id", "admins"),
    )
    op.create_index(
        "ix_catalog_imports_status_applied_at", "catalog_imports", ["status", "applied_at"]
    )


def downgrade() -> None:
    op.drop_table("catalog_imports")
    op.drop_table("option_stock")
    op.drop_table("bearing_options")
    op.drop_table("bearings")
    op.drop_table("supplier_emails")
    op.drop_table("suppliers")
    op.drop_table("brands")
