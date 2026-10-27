"""Quote SQL. Customer reads take customer_id as a required argument (BR-5,
ARCHITECTURE.md §3 rule 3), so a customer can never load another customer's quote."""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import ColumnElement, func, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.like import contains_pattern
from app.modules.customers.models import Customer
from app.modules.quotes.models import QuoteRequest, QuoteStatusHistory

IDEMPOTENCY_CONSTRAINT = "uq_quote_requests_customer_id_idempotency_key"


@dataclass(frozen=True)
class QuoteAdminRow:
    quote: QuoteRequest
    customer_company: str | None
    customer_email: str


@dataclass(frozen=True)
class QuoteFilters:
    status: str | None = None
    customer_id: uuid.UUID | None = None
    supplier_id: uuid.UUID | None = None
    channel: str | None = None
    reply_via: str | None = None
    is_backorder: bool | None = None  # True: order requests only; False: quote requests only
    created_from: datetime | None = None
    created_to: datetime | None = None
    q: str | None = None  # reference, bearing number, customer company or email


class QuoteRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def next_reference_number(self) -> int:
        result = await self.session.execute(text("SELECT nextval('quote_reference_seq')"))
        return int(result.scalar_one())

    async def add(self, quote: QuoteRequest, history: QuoteStatusHistory) -> bool:
        """Inserts the quote and its first history row. Returns False, changing nothing, if the
        customer already used this idempotency key (a concurrent duplicate submit)."""
        try:
            async with self.session.begin_nested():
                self.session.add(quote)
                await self.session.flush()
        except IntegrityError as exc:
            if IDEMPOTENCY_CONSTRAINT in str(exc.orig):
                return False
            raise
        self.session.add(history)
        await self.session.flush()
        return True

    async def add_history(self, history: QuoteStatusHistory) -> None:
        self.session.add(history)

    async def get_by_idempotency_key(
        self, customer_id: uuid.UUID, idempotency_key: str
    ) -> QuoteRequest | None:
        stmt = select(QuoteRequest).where(
            QuoteRequest.customer_id == customer_id,
            QuoteRequest.idempotency_key == idempotency_key,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    # --- Customer reads (always scoped) -----------------------------------------------------

    async def get_for_customer(
        self, customer_id: uuid.UUID, quote_id: uuid.UUID
    ) -> QuoteRequest | None:
        stmt = select(QuoteRequest).where(
            QuoteRequest.id == quote_id, QuoteRequest.customer_id == customer_id
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_for_customer(
        self, customer_id: uuid.UUID, *, status: str | None, offset: int, limit: int
    ) -> tuple[list[QuoteRequest], int]:
        conditions: list[ColumnElement[bool]] = [QuoteRequest.customer_id == customer_id]
        if status is not None:
            conditions.append(QuoteRequest.status == status)
        total = (
            await self.session.execute(
                select(func.count()).select_from(QuoteRequest).where(*conditions)
            )
        ).scalar_one()
        stmt = (
            select(QuoteRequest)
            .where(*conditions)
            .order_by(QuoteRequest.created_at.desc(), QuoteRequest.id.desc())
            .offset(offset)
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars()), total

    # --- Admin ------------------------------------------------------------------------------

    async def get(self, quote_id: uuid.UUID) -> QuoteAdminRow | None:
        stmt = (
            select(QuoteRequest, Customer.company_name, Customer.email)
            .join(Customer, Customer.id == QuoteRequest.customer_id)
            .where(QuoteRequest.id == quote_id)
        )
        row = (await self.session.execute(stmt)).one_or_none()
        return QuoteAdminRow(row[0], row[1], row[2]) if row else None

    async def get_for_update(self, quote_id: uuid.UUID) -> QuoteRequest | None:
        """Locks the row so concurrent status changes record the right from_status."""
        stmt = select(QuoteRequest).where(QuoteRequest.id == quote_id).with_for_update()
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def search(
        self, filters: QuoteFilters, *, offset: int, limit: int
    ) -> tuple[list[QuoteAdminRow], int]:
        conditions: list[ColumnElement[bool]] = []
        if filters.status is not None:
            conditions.append(QuoteRequest.status == filters.status)
        if filters.customer_id is not None:
            conditions.append(QuoteRequest.customer_id == filters.customer_id)
        if filters.supplier_id is not None:
            conditions.append(QuoteRequest.supplier_id == filters.supplier_id)
        if filters.channel is not None:
            conditions.append(QuoteRequest.channel == filters.channel)
        if filters.reply_via is not None:
            conditions.append(QuoteRequest.reply_via == filters.reply_via)
        if filters.is_backorder is not None:
            conditions.append(QuoteRequest.is_backorder.is_(filters.is_backorder))
        if filters.created_from is not None:
            conditions.append(QuoteRequest.created_at >= filters.created_from)
        if filters.created_to is not None:
            conditions.append(QuoteRequest.created_at < filters.created_to)
        if filters.q:
            pattern = contains_pattern(filters.q)
            conditions.append(
                or_(
                    QuoteRequest.reference.ilike(pattern),
                    QuoteRequest.snapshot_bearing_number.ilike(pattern),
                    Customer.company_name.ilike(pattern),
                    Customer.email.ilike(pattern),
                )
            )
        base = select(QuoteRequest, Customer.company_name, Customer.email).join(
            Customer, Customer.id == QuoteRequest.customer_id
        )
        total = (
            await self.session.execute(
                select(func.count()).select_from(base.where(*conditions).subquery())
            )
        ).scalar_one()
        stmt = (
            base.where(*conditions)
            .order_by(QuoteRequest.created_at.desc(), QuoteRequest.id.desc())
            .offset(offset)
            .limit(limit)
        )
        rows = (await self.session.execute(stmt)).all()
        return [QuoteAdminRow(q, company, email) for q, company, email in rows], total

    async def history(self, quote_id: uuid.UUID) -> list[QuoteStatusHistory]:
        stmt = (
            select(QuoteStatusHistory)
            .where(QuoteStatusHistory.quote_id == quote_id)
            .order_by(QuoteStatusHistory.created_at, QuoteStatusHistory.id)
        )
        return list((await self.session.execute(stmt)).scalars())
