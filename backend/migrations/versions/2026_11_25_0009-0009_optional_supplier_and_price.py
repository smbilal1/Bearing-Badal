"""Options may have no supplier; options get an admin-only price.

The stock list (Item, Brand, Quantity, Price) has no supplier, so bearing_options.supplier_id
and the quote's copy of it become optional. The natural-key index treats a missing supplier as
one value (NULLS NOT DISTINCT, Postgres 15+), so importing the same file twice updates the
options instead of creating duplicates. The price lives in option_stock next to the quantity:
customer-facing code never reads that table (BR-1).

Downgrade fails once an option or quote without a supplier exists: give them a supplier first.

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_KEY = ["bearing_id", "brand_id", "supplier_id", sa.text("coalesce(type, '')")]


def upgrade() -> None:
    op.alter_column("bearing_options", "supplier_id", nullable=True)
    op.drop_index("uq_bearing_options_natural_key", table_name="bearing_options")
    op.create_index(
        "uq_bearing_options_natural_key",
        "bearing_options",
        _KEY,
        unique=True,
        postgresql_nulls_not_distinct=True,
    )
    op.alter_column("quote_requests", "supplier_id", nullable=True)
    op.alter_column("quote_requests", "snapshot_supplier", nullable=True)
    op.add_column("option_stock", sa.Column("price", sa.Numeric(12, 2), nullable=True))
    op.create_check_constraint(
        op.f("ck_option_stock_price_not_negative"), "option_stock", "price >= 0"
    )


def downgrade() -> None:
    op.drop_constraint("ck_option_stock_price_not_negative", "option_stock", type_="check")
    op.drop_column("option_stock", "price")
    op.alter_column("quote_requests", "snapshot_supplier", nullable=False)
    op.alter_column("quote_requests", "supplier_id", nullable=False)
    op.drop_index("uq_bearing_options_natural_key", table_name="bearing_options")
    op.create_index("uq_bearing_options_natural_key", "bearing_options", _KEY, unique=True)
    op.alter_column("bearing_options", "supplier_id", nullable=False)
