"""The admin portal's overview page in one request (added 2026-11-26)."""

import asyncio
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.core.clock import Clock, utcnow
from app.modules.customers.access import AccessStatus, access_status
from app.modules.customers.models import Customer
from app.modules.overview.repository import OverviewCounts
from app.modules.quotes.repository import QuoteAdminRow

RECENT_QUOTES = 6
AWAITING_APPROVAL = 5


class OverviewReads(Protocol):
    async def counts(self, now: datetime) -> OverviewCounts: ...
    async def recent_quotes(self, limit: int) -> list[QuoteAdminRow]: ...
    async def awaiting_approval(self, now: datetime, limit: int) -> list[Customer]: ...


@dataclass(frozen=True)
class Overview:
    counts: OverviewCounts
    recent_quotes: list[QuoteAdminRow]
    awaiting_approval: list[tuple[Customer, AccessStatus]]


class AdminOverviewService:
    def __init__(self, *, reads: OverviewReads, clock: Clock = utcnow) -> None:
        self.reads = reads
        self.clock = clock

    async def overview(self) -> Overview:
        """Counts, latest requests and accounts awaiting approval, read at the same time."""
        now = self.clock()
        counts, quotes, customers = await asyncio.gather(
            self.reads.counts(now),
            self.reads.recent_quotes(RECENT_QUOTES),
            self.reads.awaiting_approval(now, AWAITING_APPROVAL),
        )
        return Overview(
            counts=counts,
            recent_quotes=quotes,
            awaiting_approval=[(c, access_status(c, now)) for c in customers],
        )
