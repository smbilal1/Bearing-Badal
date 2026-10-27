"""Bearing options get a city: where the bearing is offered (customer city filter).

Revision ID: 0008
Revises: 0007
Create Date: 2026-10-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("bearing_options", sa.Column("city", postgresql.CITEXT(), nullable=True))
    op.create_index("ix_bearing_options_city", "bearing_options", ["city"])


def downgrade() -> None:
    op.drop_index("ix_bearing_options_city", table_name="bearing_options")
    op.drop_column("bearing_options", "city")
