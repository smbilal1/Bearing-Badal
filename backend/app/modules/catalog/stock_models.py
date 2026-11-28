"""Stock quantities and prices (DATABASE.md §3.2, BR-1). Both are admin-only.

Only admin services, the import service, and later AvailabilityService and QuoteService may
import this module. An import-linter contract in pyproject.toml forbids customer-facing code
from importing it.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class OptionStock(Base):
    """1:1 with bearing_options, created in the same transaction as the option. A missing row
    means qty 0 (not available), never an error."""

    __tablename__ = "option_stock"
    __table_args__ = (
        CheckConstraint("qty >= 0", name="qty_not_negative"),
        CheckConstraint("price >= 0", name="price_not_negative"),
    )

    option_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bearing_options.id", ondelete="RESTRICT"), primary_key=True
    )
    qty: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    # Our selling price per piece (added 2026-11-25). Admin-only like qty: customers get
    # quotes, never prices. None: not set.
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("admins.id", ondelete="RESTRICT")
    )  # null for imports
