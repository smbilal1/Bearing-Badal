"""Catalog search indexes (DATABASE.md section 4; section 9, step 7).

- text_pattern_ops B-tree: prefix search (LIKE 'term%') under Neon's en_US.UTF-8 collation,
  where the plain unique B-tree cannot serve LIKE.
- Trigram GIN on number_normalized: similarity fallback.
- Trigram GIN on (name::text) for brands and suppliers: gin_trgm_ops does not accept citext.

Built without CONCURRENTLY: that cannot run inside Alembic's transaction, and the tables are
empty or small when this runs. Rebuild with CONCURRENTLY by hand if ever needed on a big table.

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-10
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX ix_bearings_number_normalized_prefix "
        "ON bearings (number_normalized text_pattern_ops)"
    )
    op.execute(
        "CREATE INDEX ix_bearings_number_normalized_trgm "
        "ON bearings USING gin (number_normalized gin_trgm_ops)"
    )
    op.execute("CREATE INDEX ix_brands_name_trgm ON brands USING gin ((name::text) gin_trgm_ops)")
    op.execute(
        "CREATE INDEX ix_suppliers_name_trgm ON suppliers USING gin ((name::text) gin_trgm_ops)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX ix_suppliers_name_trgm")
    op.execute("DROP INDEX ix_brands_name_trgm")
    op.execute("DROP INDEX ix_bearings_number_normalized_trgm")
    op.execute("DROP INDEX ix_bearings_number_normalized_prefix")
