"""Catalog repository SQL, compiled for Postgres without a database.

Catches statement-construction errors early and pins the query shapes the design relies on
(DATABASE.md §4): prefix + trigram matching, citext names cast to text, and no option_stock
in customer-facing queries (BR-1). Behaviour against real Postgres: tests/integration.
"""

import re
import uuid
from datetime import UTC, datetime
from typing import Any, cast

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.admin_repository import CatalogAdminRepository
from app.modules.catalog.importer import KEEP_CITY
from app.modules.catalog.repository import CatalogRepository
from app.modules.suppliers.repository import SupplierRepository

NOW = datetime(2026, 10, 1, tzinfo=UTC)
PG = postgresql.dialect()  # type: ignore[no-untyped-call]


class _Result:
    def scalar_one(self) -> int:
        return 0

    def scalar_one_or_none(self) -> None:
        return None

    def scalars(self) -> list[Any]:
        return []

    def all(self) -> list[Any]:
        return []

    def __iter__(self) -> Any:
        return iter([])


class RecordingSession:
    def __init__(self) -> None:
        self.sql: list[str] = []

    async def execute(self, statement: Any, params: Any = None) -> _Result:
        self.sql.append(str(statement.compile(dialect=PG)))
        return _Result()


@pytest.fixture
def session() -> RecordingSession:
    return RecordingSession()


def as_session(session: RecordingSession) -> AsyncSession:
    return cast(AsyncSession, session)


async def test_customer_search_shape(session: RecordingSession) -> None:
    await CatalogRepository(as_session(session)).search_bearings(
        q="6205-2rs",
        brand_id=uuid.uuid4(),
        supplier_id=None,
        active_only=True,
        offset=0,
        limit=20,
    )
    # One round trip: the page and its total (count(*) OVER ()); an empty first page needs no
    # separate count.
    [search_sql] = session.sql
    assert "count(*) OVER ()" in search_sql
    assert "bearings.number_normalized LIKE" in search_sql
    assert "bearings.number_normalized %% " in search_sql  # pg_trgm operator, escaped
    assert "CAST(brands.name AS TEXT) ILIKE" in search_sql
    assert "CAST(suppliers.name AS TEXT) ILIKE" in search_sql
    assert "bearing_options.is_active IS true" in search_sql
    assert "option_stock" not in search_sql
    assert "similarity(bearings.number_normalized" in search_sql
    # exact > prefix > similarity, then a stable key ending in id (stable offset paging)
    assert re.search(
        r"ORDER BY CASE .* DESC, bearings\.number_normalized, bearings\.id\s+LIMIT",
        search_sql,
        re.S,
    )


async def test_short_terms_skip_trigram(session: RecordingSession) -> None:
    await CatalogRepository(as_session(session)).search_bearings(
        q="62", active_only=True, offset=0, limit=20
    )
    assert "%% " not in session.sql[0]


async def test_customer_option_listing_never_touches_stock(session: RecordingSession) -> None:
    await CatalogRepository(as_session(session)).options_for_bearings(
        [uuid.uuid4()], active_only=True
    )
    assert "option_stock" not in session.sql[0]
    assert "brands.is_active IS true" in session.sql[0]


async def test_admin_statements_compile(session: RecordingSession) -> None:
    repo = CatalogAdminRepository(as_session(session))
    option_id = uuid.uuid4()
    await repo.list_option_rows(bearing_id=uuid.uuid4(), is_active=True, offset=0, limit=10)
    await repo.set_stock(option_id, 5, None, NOW)
    await repo.lock_imports()
    await repo.bearing_states(["62052RS"])
    await repo.option_states([uuid.uuid4()])
    await repo.insert_bearings(
        [{"id": uuid.uuid4(), "number": "6205", "number_normalized": "6205", "description": None}],
        NOW,
    )
    await repo.upsert_stock([(option_id, 1), (uuid.uuid4(), 2)], None, NOW)
    await repo.update_bearing_descriptions([(uuid.uuid4(), "x")], NOW)
    await repo.update_options(
        [(option_id, None, False, "Lahore"), (option_id, None, True, KEEP_CITY)], NOW
    )
    await repo.deactivate_options([option_id], NOW)
    await repo.latest_applied_import_id()
    await repo.list_imports(offset=0, limit=10)
    await repo.search_brands(q="sk", is_active=True, offset=0, limit=10)
    await SupplierRepository(as_session(session)).search(q="kb", is_active=None, offset=0, limit=10)

    sql = "\n".join(session.sql)
    assert "LEFT OUTER JOIN option_stock" in sql
    assert "ON CONFLICT (option_id) DO UPDATE SET qty = excluded.qty" in sql
    assert "pg_advisory_xact_lock" in sql
    assert "CAST(brands.name AS TEXT) ILIKE" in sql
    assert "CAST(suppliers.name AS TEXT) ILIKE" in sql
    updates = [u for u in session.sql if u.startswith("UPDATE bearing_options")]
    # One statement sets the city; the other (KEEP_CITY) leaves it alone.
    assert ["city=" in u for u in updates if "supplier_part_no=" in u] == [True, False]


async def test_brand_filter_list_shape(session: RecordingSession) -> None:
    """Active brands with an orderable option; the EXISTS is correlated to the outer brand."""
    await CatalogRepository(as_session(session)).list_brands_with_options()
    [sql] = session.sql
    outer, _, subquery = sql.partition("EXISTS")
    assert "FROM brands" in outer and "brands.is_active IS true" in outer
    assert "bearing_options.brand_id = brands.id" in subquery
    assert "FROM bearing_options" in subquery and "brands," not in subquery
    assert "FROM brands" not in subquery
    assert "option_stock" not in sql  # BR-1
    assert sql.rstrip().endswith("ORDER BY brands.name")


async def test_customer_listing_search_shape(session: RecordingSession) -> None:
    """One row per option; the brand-name match is on the option's own brand; never the
    supplier name; city by equality (citext); no stock (BR-1)."""
    repo = CatalogRepository(as_session(session))
    await repo.search_listings(
        q="6205-2rs", brand_id=uuid.uuid4(), city="Lahore", offset=0, limit=20
    )
    count_sql, search_sql = session.sql
    for sql in (count_sql, search_sql):
        assert "FROM bearing_options JOIN bearings" in sql
        assert "bearing_options.bearing_id IN" in sql
        assert "CAST(brands.name AS TEXT) ILIKE" in sql
        assert "suppliers.name" not in sql
        assert "bearing_options.city = " in sql
        assert "bearing_options.brand_id = " in sql
        assert "suppliers.is_active IS true" in sql
        assert "option_stock" not in sql
    assert "ORDER BY CASE WHEN" in search_sql
    assert "bearing_options.type NULLS FIRST" in search_sql


async def test_customer_listing_filters_ignore_their_own_filter(
    session: RecordingSession,
) -> None:
    repo = CatalogRepository(as_session(session))
    await repo.listing_filters(q="6205", brand_id=uuid.uuid4(), city="Lahore")
    brands_sql, cities_sql = session.sql
    assert brands_sql.startswith("SELECT DISTINCT brands.id, brands.name")
    assert "bearing_options.city = " in brands_sql
    assert "bearing_options.brand_id = " not in brands_sql
    assert cities_sql.startswith("SELECT DISTINCT bearing_options.city")
    assert "bearing_options.brand_id = " in cities_sql
    assert "bearing_options.city = " not in cities_sql
    assert "bearing_options.city IS NOT NULL" in cities_sql
    for sql in (brands_sql, cities_sql):
        assert "suppliers.name" not in sql and "option_stock" not in sql
