"""Admin overview: one request, reads run concurrently, counts as the lists count them."""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

from app.modules.customers.models import Customer
from app.modules.overview.repository import OverviewCounts
from app.modules.overview.schemas import OverviewAdminOut
from app.modules.overview.service import AdminOverviewService
from app.modules.quotes.repository import QuoteAdminRow

NOW = datetime(2026, 11, 26, 12, tzinfo=UTC)


def customer(trial_ends_in_days: int) -> Customer:
    return Customer(
        id=uuid.uuid4(),
        email=f"{uuid.uuid4().hex[:6]}@example.com",
        company_name=None,
        contact_name=None,
        phone_e164=None,
        notes=None,
        is_active=True,
        approved_at=None,
        trial_ends_at=NOW + timedelta(days=trial_ends_in_days),
        password_hash="x",
        created_at=NOW,
        updated_at=NOW,
    )


class SlowReads:
    """Each read waits 0.2 s; run one after another they would take 0.6 s."""

    def __init__(self) -> None:
        self.expired, self.trial = customer(-1), customer(3)

    async def counts(self, now: datetime) -> OverviewCounts:
        await asyncio.sleep(0.2)
        return OverviewCounts(
            new_requests=2, trial=1, trial_expired=1, approved=5, active_bearings=134
        )

    async def recent_quotes(self, limit: int) -> list[QuoteAdminRow]:
        await asyncio.sleep(0.2)
        return []

    async def awaiting_approval(self, now: datetime, limit: int) -> list[Customer]:
        await asyncio.sleep(0.2)
        return [self.expired, self.trial]


async def test_reads_run_concurrently_and_statuses_are_computed() -> None:
    reads = SlowReads()
    service = AdminOverviewService(reads=reads, clock=lambda: NOW)
    loop = asyncio.get_running_loop()
    started = loop.time()
    overview = await service.overview()
    assert loop.time() - started < 0.45  # concurrent, not 0.6 s
    out = OverviewAdminOut.from_overview(overview)
    assert (out.new_requests, out.trial, out.trial_expired) == (2, 1, 1)
    assert (out.approved_customers, out.active_bearings) == (5, 134)
    assert [c.access_status for c in out.awaiting_approval] == ["trial_expired", "trial"]
