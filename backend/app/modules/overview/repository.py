"""Admin overview reads (added 2026-11-26). Each method opens its own short read session, so the
service can run them at the same time: one HTTP request, but only one database round trip of
waiting for all three, instead of the seven requests the overview page used to make.

The counts use exactly the filters of the lists the overview tiles link to (customers
?status=..., quotes ?status=requested, bearings ?is_active=true), so the numbers match.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import ColumnElement, ScalarSelect, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.catalog.models import Bearing
from app.modules.customers.access import access_status_clause
from app.modules.customers.models import Customer
from app.modules.quotes.models import QuoteRequest
from app.modules.quotes.repository import QuoteAdminRow, QuoteFilters, QuoteRepository


@dataclass(frozen=True)
class OverviewCounts:
    new_requests: int
    trial: int
    trial_expired: int
    approved: int
    active_bearings: int


class OverviewRepository:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self.sessions = sessions

    async def counts(self, now: datetime) -> OverviewCounts:
        def count(model: Any, *conditions: ColumnElement[bool]) -> ScalarSelect[int]:
            return select(func.count()).select_from(model).where(*conditions).scalar_subquery()

        stmt = select(
            count(QuoteRequest, QuoteRequest.status == "requested"),
            count(Customer, access_status_clause("trial", now)),
            count(Customer, access_status_clause("trial_expired", now)),
            count(Customer, access_status_clause("approved", now)),
            count(Bearing, Bearing.is_active.is_(True)),
        )
        async with self.sessions() as session:
            row = (await session.execute(stmt)).one()
        return OverviewCounts(*(int(value) for value in row))

    async def recent_quotes(self, limit: int) -> list[QuoteAdminRow]:
        async with self.sessions() as session:
            rows, _ = await QuoteRepository(session).search(QuoteFilters(), offset=0, limit=limit)
        return rows

    async def awaiting_approval(self, now: datetime, limit: int) -> list[Customer]:
        """Signed-up accounts not approved yet: past their trial first, then newest."""
        expired = access_status_clause("trial_expired", now)
        stmt = (
            select(Customer)
            .where(or_(expired, access_status_clause("trial", now)))
            .order_by(case((expired, 0), else_=1), Customer.created_at.desc(), Customer.id)
            .limit(limit)
        )
        async with self.sessions() as session:
            return list((await session.execute(stmt)).scalars())
