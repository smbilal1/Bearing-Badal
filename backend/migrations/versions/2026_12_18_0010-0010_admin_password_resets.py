"""Admin "forgot password" links.

admin_password_resets: one row per emailed reset link. Only the HMAC of the link's token is
stored; a link works once and expires after a short time.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "admin_password_resets",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("admin_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("requested_ip", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_admin_password_resets"),
        sa.UniqueConstraint("token_hash", name="uq_admin_password_resets_token_hash"),
        sa.ForeignKeyConstraint(
            ["admin_id"],
            ["admins.id"],
            name="fk_admin_password_resets_admin_id_admins",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_admin_password_resets_admin_id", "admin_password_resets", ["admin_id"]
    )
    op.create_index(
        "ix_admin_password_resets_expires_at", "admin_password_resets", ["expires_at"]
    )


def downgrade() -> None:
    op.drop_table("admin_password_resets")
