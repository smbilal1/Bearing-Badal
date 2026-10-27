"""Quote requests: the customer's reply channel, and no more supplier emails.

- quote_requests.reply_via ('email' or 'whatsapp') and reply_to (the email address or phone
  number at request time). Existing quotes get 'email' and the customer's email.
- Supplier emails are no longer sent: only the business inbox is emailed. Supplier emails still
  waiting in the outbox are marked failed, so they are not sent once real email is set up.

Revision ID: 0007
Revises: 0006
Create Date: 2026-10-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SUPPLIER_EMAILS_OFF = "Supplier emails were turned off on 2026-10-25; not sent."


def upgrade() -> None:
    op.add_column(
        "quote_requests",
        sa.Column("reply_via", sa.Text(), server_default="email", nullable=False),
    )
    op.add_column("quote_requests", sa.Column("reply_to", sa.Text(), nullable=True))
    op.execute(
        """
        UPDATE quote_requests q SET reply_to = c.email
        FROM customers c WHERE c.id = q.customer_id
        """
    )
    op.alter_column("quote_requests", "reply_to", nullable=False)
    op.alter_column("quote_requests", "reply_via", server_default=None)
    op.create_check_constraint(
        "reply_via", "quote_requests", "reply_via IN ('email', 'whatsapp')"
    )

    op.execute(
        sa.text(
            """
            UPDATE outbox SET status = 'failed', last_error = :reason
            WHERE kind = 'quote_supplier' AND status IN ('pending', 'sending')
            """
        ).bindparams(reason=SUPPLIER_EMAILS_OFF)
    )


def downgrade() -> None:
    # The supplier emails marked failed above stay failed.
    op.drop_constraint("reply_via", "quote_requests", type_="check")
    op.drop_column("quote_requests", "reply_to")
    op.drop_column("quote_requests", "reply_via")
