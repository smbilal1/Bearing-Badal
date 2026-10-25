"""Customer sign-up: login by email, email-verified sign-up with a trial, admin approval.

- customers: email becomes the login (NOT NULL, unique); username is dropped; company_name
  becomes optional; new phone_e164, email_verified_at, trial_ends_at, approved_at, approved_by.
- Existing customers were all created by an admin, so they are approved as of their creation.
- pending_signups: sign-ups waiting for their email code.

The upgrade stops with a clear message if any existing customer has no email or shares one
with another customer: give those customers a unique email first.

Revision ID: 0006
Revises: 0005
Create Date: 2026-10-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

E164_CHECK = r"phone_e164 ~ '^\+[1-9][0-9]{7,14}$'"


def _ts(name: str) -> sa.Column[sa.DateTime]:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM customers WHERE email IS NULL) THEN
                RAISE EXCEPTION 'Customers without an email exist. Email is now the login: '
                    'set a unique email for each customer, then run this migration again.';
            END IF;
            IF EXISTS (SELECT email FROM customers GROUP BY email HAVING count(*) > 1) THEN
                RAISE EXCEPTION 'Several customers share an email. Email is now the login: '
                    'make each customer''s email unique, then run this migration again.';
            END IF;
        END $$;
        """
    )

    op.add_column("customers", sa.Column("phone_e164", sa.Text(), nullable=True))
    op.add_column(
        "customers", sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("customers", sa.Column("trial_ends_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("customers", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("customers", sa.Column("approved_by", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_customers_approved_by_admins",
        "customers",
        "admins",
        ["approved_by"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint("phone_e164_format", "customers", E164_CHECK)

    # Every existing customer was created by an admin: approved from the start.
    op.execute("UPDATE customers SET approved_at = created_at, approved_by = created_by")

    op.alter_column("customers", "email", existing_type=postgresql.CITEXT(), nullable=False)
    op.create_unique_constraint("uq_customers_email", "customers", ["email"])
    op.alter_column("customers", "company_name", existing_type=sa.Text(), nullable=True)
    op.drop_constraint("uq_customers_username", "customers", type_="unique")
    op.drop_column("customers", "username")

    op.create_table(
        "pending_signups",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("email", postgresql.CITEXT(), nullable=False),
        sa.Column("phone_e164", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("code_hash", sa.Text(), nullable=False),
        sa.Column("code_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=False),
        _ts("created_at"),
        _ts("updated_at"),
        sa.PrimaryKeyConstraint("id", name="pk_pending_signups"),
        sa.UniqueConstraint("email", name="uq_pending_signups_email"),
        sa.CheckConstraint(E164_CHECK, name="phone_e164_format"),
    )
    op.create_index(
        "ix_pending_signups_code_expires_at", "pending_signups", ["code_expires_at"]
    )


def downgrade() -> None:
    op.drop_table("pending_signups")

    op.add_column("customers", sa.Column("username", postgresql.CITEXT(), nullable=True))
    op.execute("UPDATE customers SET username = email")
    op.alter_column("customers", "username", existing_type=postgresql.CITEXT(), nullable=False)
    op.create_unique_constraint("uq_customers_username", "customers", ["username"])
    op.execute("UPDATE customers SET company_name = email WHERE company_name IS NULL")
    op.alter_column("customers", "company_name", existing_type=sa.Text(), nullable=False)
    op.drop_constraint("uq_customers_email", "customers", type_="unique")
    op.alter_column("customers", "email", existing_type=postgresql.CITEXT(), nullable=True)

    op.drop_constraint("phone_e164_format", "customers", type_="check")
    op.drop_constraint("fk_customers_approved_by_admins", "customers", type_="foreignkey")
    op.drop_column("customers", "approved_by")
    op.drop_column("customers", "approved_at")
    op.drop_column("customers", "trial_ends_at")
    op.drop_column("customers", "email_verified_at")
    op.drop_column("customers", "phone_e164")
