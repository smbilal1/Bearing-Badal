"""Availability & quotes: availability_checks, quote_requests, quote_status_history, outbox
(DATABASE.md section 9, step 4). Quote references use quote_reference_seq from 0001.

Revision ID: 0005
Revises: 0004
Create Date: 2026-10-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _id() -> sa.Column[sa.Uuid]:
    return sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False)


def _bigint_id() -> sa.Column[sa.BigInteger]:
    return sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False)


def _ts(name: str) -> sa.Column[sa.DateTime]:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _fk(table: str, column: str, target: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=f"fk_{table}_{column}_{target}", ondelete="RESTRICT"
    )


def upgrade() -> None:
    op.create_table(
        "availability_checks",
        _bigint_id(),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("option_id", sa.Uuid(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("is_available", sa.Boolean(), nullable=False),
        sa.Column("channel", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), server_default="check", nullable=False),
        _ts("created_at"),
        sa.PrimaryKeyConstraint("id", name="pk_availability_checks"),
        sa.CheckConstraint("quantity > 0", name="quantity_positive"),
        sa.CheckConstraint("channel IN ('app', 'whatsapp')", name="channel"),
        sa.CheckConstraint("source IN ('check', 'quote')", name="source"),
        _fk("availability_checks", "customer_id", "customers"),
        _fk("availability_checks", "option_id", "bearing_options"),
    )
    op.create_index(
        "ix_availability_checks_customer_option_created",
        "availability_checks",
        ["customer_id", "option_id", sa.text("created_at DESC")],
    )
    op.create_index("ix_availability_checks_created_at", "availability_checks", ["created_at"])

    op.create_table(
        "quote_requests",
        _id(),
        sa.Column("reference", sa.Text(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("option_id", sa.Uuid(), nullable=False),
        sa.Column("supplier_id", sa.Uuid(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("channel", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="requested", nullable=False),
        sa.Column("is_backorder", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("customer_note", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.Text(), nullable=False),
        sa.Column("snapshot_bearing_number", sa.Text(), nullable=False),
        sa.Column("snapshot_brand", sa.Text(), nullable=False),
        sa.Column("snapshot_supplier", sa.Text(), nullable=False),
        sa.Column("snapshot_type", sa.Text(), nullable=True),
        _ts("created_at"),
        _ts("updated_at"),
        sa.Column("quoted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_quote_requests"),
        sa.UniqueConstraint("reference", name="uq_quote_requests_reference"),
        sa.UniqueConstraint(
            "customer_id",
            "idempotency_key",
            name="uq_quote_requests_customer_id_idempotency_key",
        ),
        sa.CheckConstraint("quantity > 0", name="quantity_positive"),
        sa.CheckConstraint("channel IN ('app', 'whatsapp')", name="channel"),
        sa.CheckConstraint(
            "status IN ('requested', 'quoted', 'closed', 'cancelled')", name="status"
        ),
        _fk("quote_requests", "customer_id", "customers"),
        _fk("quote_requests", "option_id", "bearing_options"),
        _fk("quote_requests", "supplier_id", "suppliers"),
    )
    op.create_index(
        "ix_quote_requests_customer_created",
        "quote_requests",
        ["customer_id", sa.text("created_at DESC")],
    )
    op.create_index(
        "ix_quote_requests_status_created", "quote_requests", ["status", sa.text("created_at DESC")]
    )
    op.create_index(
        "ix_quote_requests_supplier_created",
        "quote_requests",
        ["supplier_id", sa.text("created_at DESC")],
    )
    op.create_index(
        "ix_quote_requests_created_at", "quote_requests", [sa.text("created_at DESC")]
    )
    op.create_index("ix_quote_requests_option_id", "quote_requests", ["option_id"])

    op.create_table(
        "quote_status_history",
        _bigint_id(),
        sa.Column("quote_id", sa.Uuid(), nullable=False),
        sa.Column("from_status", sa.Text(), nullable=True),
        sa.Column("to_status", sa.Text(), nullable=False),
        sa.Column("changed_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        _ts("created_at"),
        sa.PrimaryKeyConstraint("id", name="pk_quote_status_history"),
        _fk("quote_status_history", "quote_id", "quote_requests"),
        _fk("quote_status_history", "changed_by_admin_id", "admins"),
    )
    op.create_index(
        "ix_quote_status_history_quote_created",
        "quote_status_history",
        ["quote_id", "created_at"],
    )

    op.create_table(
        "outbox",
        _id(),
        sa.Column("channel", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("quote_id", sa.Uuid(), nullable=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("status", sa.Text(), server_default="pending", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        _ts("next_attempt_at"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("provider_message_id", sa.Text(), nullable=True),
        _ts("created_at"),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_outbox"),
        sa.CheckConstraint("channel IN ('email', 'whatsapp')", name="channel"),
        sa.CheckConstraint("status IN ('pending', 'sending', 'sent', 'failed')", name="status"),
        _fk("outbox", "quote_id", "quote_requests"),
    )
    op.create_index(
        "uq_outbox_quote_id_kind",
        "outbox",
        ["quote_id", "kind"],
        unique=True,
        postgresql_where=sa.text("quote_id IS NOT NULL"),
    )
    op.create_index(
        "ix_outbox_due",
        "outbox",
        ["next_attempt_at"],
        postgresql_where=sa.text("status IN ('pending', 'sending')"),
    )


def downgrade() -> None:
    op.drop_table("outbox")
    op.drop_table("quote_status_history")
    op.drop_table("quote_requests")
    op.drop_table("availability_checks")
