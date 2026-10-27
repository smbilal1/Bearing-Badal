"""B4 SQL compiled for Postgres without a database (same approach as test_catalog_sql.py).

Pins the shapes the design relies on: the stock comparison stays in SQL (BR-1), customer quote
reads are scoped by customer_id (BR-5), and the outbox claim uses a lease with SKIP LOCKED
(DATABASE.md §6). Behaviour against real Postgres: tests/integration/test_quotes_db.py.
"""

import uuid
from datetime import UTC, datetime, timedelta

from app.modules.availability.repository import AvailabilityRepository
from app.modules.catalog.repository import CatalogRepository
from app.modules.notifications.repository import OutboxRepository
from app.modules.quotes.repository import QuoteFilters, QuoteRepository
from tests.unit.test_catalog_sql import RecordingSession, as_session

NOW = datetime(2026, 10, 1, tzinfo=UTC)


class _Scalar:
    def scalar_one(self) -> int:
        return 1

    def scalar_one_or_none(self) -> None:
        return None

    def one_or_none(self) -> None:
        return None

    def scalars(self) -> list[object]:
        return []

    def all(self) -> list[object]:
        return []


class Session(RecordingSession):
    async def execute(self, statement: object, params: object = None) -> _Scalar:  # type: ignore[override]
        await super().execute(statement, params)
        return _Scalar()


async def test_stock_is_compared_in_sql_only() -> None:
    session = Session()
    await AvailabilityRepository(as_session(session)).has_stock(uuid.uuid4(), 5)
    [sql] = session.sql
    assert "EXISTS (SELECT" in sql
    assert "option_stock.qty >= " in sql
    # Only a boolean comes back: the qty column itself is never selected.
    assert not sql.split("WHERE")[0].count("option_stock.qty")


async def test_orderable_option_requires_everything_active_and_skips_stock() -> None:
    session = Session()
    await CatalogRepository(as_session(session)).get_orderable_option(uuid.uuid4())
    [sql] = session.sql
    for table in ("bearing_options", "bearings", "brands", "suppliers"):
        assert f"{table}.is_active IS true" in sql
    assert "option_stock" not in sql


async def test_customer_quote_reads_are_scoped() -> None:
    session = Session()
    repo = QuoteRepository(as_session(session))
    customer_id = uuid.uuid4()
    await repo.get_for_customer(customer_id, uuid.uuid4())
    await repo.list_for_customer(customer_id, status=None, offset=0, limit=10)
    for sql in session.sql:
        assert "quote_requests.customer_id = " in sql


async def test_quote_statements_compile() -> None:
    session = Session()
    repo = QuoteRepository(as_session(session))
    await repo.next_reference_number()
    await repo.get_for_update(uuid.uuid4())
    await repo.search(
        QuoteFilters(
            status="requested",
            customer_id=uuid.uuid4(),
            supplier_id=uuid.uuid4(),
            channel="app",
            reply_via="whatsapp",
            is_backorder=True,
            created_from=NOW,
            created_to=NOW + timedelta(days=1),
            q="62_05%",
        ),
        offset=0,
        limit=10,
    )
    await repo.history(uuid.uuid4())
    sql = "\n".join(session.sql)
    assert "nextval('quote_reference_seq')" in sql
    assert "FOR UPDATE" in sql
    assert "customers.company_name ILIKE" in sql
    assert "quote_requests.reply_via = " in sql
    assert "quote_requests.is_backorder IS true" in sql
    assert "ORDER BY quote_requests.created_at DESC, quote_requests.id DESC" in sql


async def test_outbox_claim_uses_a_lease_and_skip_locked() -> None:
    session = Session()
    repo = OutboxRepository(as_session(session))
    await repo.claim(
        channel="email", now=NOW, lease_until=NOW + timedelta(minutes=5), max_attempts=8, limit=20
    )
    await repo.fail_abandoned(channel="email", now=NOW, max_attempts=8)
    await repo.finish(uuid.uuid4(), NOW, status="sent", sent_at=NOW)
    claim, abandoned, finish = session.sql

    assert claim.startswith("UPDATE outbox SET")
    assert "attempts=(outbox.attempts + " in claim
    assert "FOR UPDATE SKIP LOCKED" in claim
    assert "outbox.channel = " in claim and "outbox.attempts < " in claim
    assert "outbox.locked_until < " in claim  # expired leases are reclaimed
    assert "RETURNING" in claim
    assert "outbox.attempts >= " in abandoned
    # The finish only applies while this worker still holds the lease.
    assert "outbox.status = " in finish and "outbox.locked_until = " in finish
