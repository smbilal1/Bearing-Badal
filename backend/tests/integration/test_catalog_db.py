"""Catalog behaviour only Postgres can prove: citext and expression unique indexes, the
option_stock CHECK, search through pg_trgm and text_pattern_ops (including the query plan on
~50k options), bulk import apply/revert, and BR-1 on the real customer read path.

Every test runs in a rolled-back transaction (see conftest.db).
"""

import time
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import container
from app.core.exceptions import ConflictError
from app.modules.catalog.admin_service import CatalogAdminService
from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.schemas import BearingCustomerOut
from tests.br1 import STOCK_SENTINEL, assert_no_stock_leak

pytestmark = pytest.mark.integration

ADMIN_PASSWORD = "admin password 1"


class CapturingSession:
    """Delegates to the real session and keeps the statements, so tests can EXPLAIN them."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.statements: list[Any] = []

    async def execute(self, statement: Any, *args: Any, **kwargs: Any) -> Any:
        self.statements.append(statement)
        return await self.session.execute(statement, *args, **kwargs)


async def seed(db: AsyncSession) -> tuple[CatalogAdminService, dict[str, Any]]:
    catalog = container.build_catalog_admin_service(db)
    suppliers = container.build_supplier_admin_service(db)
    skf = await catalog.create_brand("ITest SKF")
    fag = await catalog.create_brand("ITest FAG")
    kbh, _ = await suppliers.create(name="ITest Karachi Bearing House")
    bearing = await catalog.create_bearing("6205-2RS", "Deep groove")
    option = await catalog.create_option(
        bearing_id=bearing.id,
        brand_id=skf.id,
        supplier_id=kbh.id,
        type="2RS",
        qty=STOCK_SENTINEL,
    )
    return catalog, {"skf": skf, "fag": fag, "kbh": kbh, "bearing": bearing, "option": option}


async def test_unique_rules(db: AsyncSession) -> None:
    catalog, ids = await seed(db)
    with pytest.raises(ConflictError):
        await catalog.create_brand("itest skf")  # citext
    with pytest.raises(ConflictError):
        await catalog.create_bearing("6205 2rs")  # number_normalized
    no_type = await catalog.create_option(
        bearing_id=ids["bearing"].id, brand_id=ids["skf"].id, supplier_id=ids["kbh"].id
    )
    assert no_type.option.type is None
    with pytest.raises(ConflictError):  # coalesce(type, '') makes NULL types collide
        await catalog.create_option(
            bearing_id=ids["bearing"].id, brand_id=ids["skf"].id, supplier_id=ids["kbh"].id
        )
    # Each conflict only rolled back its savepoint.
    assert (await catalog.get_option(ids["option"].option.id)).qty == STOCK_SENTINEL


async def test_stock_cannot_go_negative(db: AsyncSession) -> None:
    _, ids = await seed(db)
    with pytest.raises(IntegrityError):
        async with db.begin_nested():
            await db.execute(
                text("UPDATE option_stock SET qty = -1 WHERE option_id = :id"),
                {"id": ids["option"].option.id},
            )


async def test_search_matching_and_active_filter(db: AsyncSession) -> None:
    catalog, ids = await seed(db)
    await catalog.create_bearing("6205-ZZ")  # no options: hidden from customers
    repo = CatalogRepository(db)

    async def customer_search(q: str) -> list[str]:
        items, _ = await repo.search_bearings(q=q, active_only=True, offset=0, limit=20)
        return [b.number for b in items]

    assert await customer_search("6205 2rs") == ["6205-2RS"]  # formatting-tolerant
    assert await customer_search("62") == ["6205-2RS"]  # prefix
    assert await customer_search("2052RS") == ["6205-2RS"]  # trigram, not a prefix
    assert await customer_search("karachi") == ["6205-2RS"]  # supplier name
    assert await customer_search("itest skf") == ["6205-2RS"]  # brand name

    admin_items, _ = await repo.search_bearings(q="6205", active_only=False, offset=0, limit=20)
    assert {b.number for b in admin_items} == {"6205-2RS", "6205-ZZ"}

    await catalog.update_brand(ids["skf"].id, {"is_active": False})
    assert await customer_search("6205") == []  # FR-CAT-7: inactive brand hides the option


async def test_customer_listing_search_on_postgres(db: AsyncSession) -> None:
    """One result per option, city filter (citext), filter choices, no supplier matching."""
    catalog, ids = await seed(db)
    await catalog.update_option(ids["option"].option.id, {"city": "lahore"})
    repo = CatalogRepository(db)

    items, total = await repo.search_listings(
        q="6205 2rs", brand_id=None, city="LAHORE", offset=0, limit=20
    )
    assert total == 1 and items[0].option.id == ids["option"].option.id
    assert items[0].option.city == "Lahore"
    filters = await repo.listing_filters(q="6205", brand_id=None, city=None)
    assert "ITest SKF" in [name for _, name in filters.brands]
    assert "Lahore" in filters.cities
    none, total = await repo.search_listings(
        q="itest karachi", brand_id=None, city=None, offset=0, limit=20
    )
    assert (none, total) == ([], 0)  # suppliers are not searchable by customers
    assert_no_stock_leak([str(i.option.city) + i.bearing_number for i in items])


async def test_customer_read_path_never_exposes_stock(db: AsyncSession) -> None:
    """BR-1 on real Postgres: seeded stock is the sentinel; the customer output omits it."""
    await seed(db)
    repo = CatalogRepository(db)
    items, _ = await repo.search_bearings(q="6205", active_only=True, offset=0, limit=20)
    options = await repo.options_for_bearings([b.id for b in items], active_only=True)
    output = [
        BearingCustomerOut.from_parts(b, [o for o in options if o.option.bearing_id == b.id])
        for b in items
    ]
    assert output[0].options[0].brand.name == "ITest SKF"
    assert_no_stock_leak([o.model_dump_json() for o in output])


async def test_import_apply_and_revert_on_postgres(db: AsyncSession) -> None:
    catalog, ids = await seed(db)
    admin = await container.build_admin_account_service(db).create(
        email="itest.import@example.com",
        full_name="Importer",
        password=ADMIN_PASSWORD,
        role="admin",
    )
    service = container.build_catalog_import_service(db)
    data = (
        b"bearing_number,brand,supplier,type,stock,description\n"
        b"6205-2RS,ITest SKF,ITest Karachi Bearing House,2RS,5,Changed\n"
        b"6205-2RS,ITest FAG,ITest Karachi Bearing House,2RS,8,\n"
        b"7000,ITest FAG,ITest Karachi Bearing House,,3,\n"
    )
    preview = await service.preview(data=data, filename="itest.csv", admin_id=admin.id)
    assert preview.rows_error == 0, preview.error_report
    option_id, bearing_id = ids["option"].option.id, ids["bearing"].id
    applied = await service.apply(preview.id)
    assert applied.status == "applied"
    assert applied.summary["options_created"] == 2
    import_id = applied.id
    db.expire_all()  # bulk Core writes bypass the identity map; re-read from the database
    assert (await catalog.get_option(option_id)).qty == 5

    reverted = await service.revert(import_id)
    assert reverted.status == "reverted"
    db.expire_all()
    assert (await catalog.get_option(option_id)).qty == STOCK_SENTINEL
    bearing, options = await catalog.bearing_detail(bearing_id)
    assert bearing.description == "Deep groove"
    # The option the import created is gone again; so is bearing 7000.
    assert [(o.brand_name, o.option.is_active) for o in options] == [("ITest SKF", True)]
    found, _ = await CatalogRepository(db).search_bearings(
        q="7000", active_only=False, offset=0, limit=10
    )
    assert found == []


async def _seed_large_catalog(db: AsyncSession, ids: dict[str, Any], count: int) -> None:
    """~count bearings with one option each, inserted in SQL for speed, plus 'B012340' as a
    known search target.

    Numbers are varied (md5-derived prefixes), like a real catalog. Near-identical synthetic
    numbers ('B000001', 'B000002', ...) share most trigrams, which makes the planner's choice
    between the trigram index and a sequential scan a coin toss and the plan assertions flaky.
    """
    await db.execute(
        text(
            "INSERT INTO bearings (number, number_normalized) "
            "SELECT n, n FROM ("
            "  SELECT upper(substr(md5(g::text), 1, 4)) || lpad(g::text, 5, '0') AS n"
            "  FROM generate_series(1, :n) g"
            ") x UNION ALL SELECT 'B012340', 'B012340'"
        ),
        {"n": count},
    )
    await db.execute(
        text(
            "INSERT INTO bearing_options (bearing_id, brand_id, supplier_id) "
            "SELECT b.id, CAST(:brand AS uuid), CAST(:supplier AS uuid) FROM bearings b "
            "WHERE NOT EXISTS (SELECT 1 FROM bearing_options o WHERE o.bearing_id = b.id)"
        ),
        {"brand": ids["skf"].id, "supplier": ids["kbh"].id},
    )
    await db.execute(
        text(
            "INSERT INTO option_stock (option_id, qty) SELECT o.id, 1 FROM bearing_options o "
            "LEFT JOIN option_stock s ON s.option_id = o.id WHERE s.option_id IS NULL"
        )
    )
    for table in ("bearings", "bearing_options", "brands", "suppliers"):
        await db.execute(text(f"ANALYZE {table}"))


async def _explain(db: AsyncSession, statement: Any) -> str:
    connection = await db.connection()
    sql = str(statement.compile(dialect=connection.dialect, compile_kwargs={"literal_binds": True}))
    result = await connection.exec_driver_sql(f"EXPLAIN {sql}")
    return "\n".join(row[0] for row in result)


async def test_search_uses_indexes_on_a_large_catalog(db: AsyncSession) -> None:
    """Acceptance for B3: search plans use the prefix and trigram indexes on ~50k options,
    and the customer search stays fast (NFR-1). Timing includes the network round trip to
    Neon, so the bound is loose; the plan assertions are the real check."""
    _, ids = await seed(db)
    await _seed_large_catalog(db, ids, 50_000)

    capture = CapturingSession(db)
    repo = CatalogRepository(capture)  # type: ignore[arg-type]
    started = time.perf_counter()
    items, total = await repo.search_bearings(q="B01234", active_only=True, offset=0, limit=20)
    elapsed = time.perf_counter() - started
    assert total >= 1 and items[0].number_normalized == "B012340"

    plan = await _explain(db, capture.statements[-1])
    assert "ix_bearings_number_normalized_prefix" in plan, plan
    assert "ix_bearings_number_normalized_trgm" in plan, plan
    assert elapsed < 2.0, f"search took {elapsed:.3f}s"
