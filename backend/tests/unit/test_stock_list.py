"""The stock list (2026-11-25): items without a supplier, admin-only prices, '6014-2Z NKE' as a
search term, the one-row data entry form, and imports that create brands."""

import uuid
from decimal import Decimal

import pytest

from app.core.exceptions import ConflictError
from app.modules.catalog.schemas import BearingListingCustomerOut
from tests.br1 import assert_no_stock_leak
from tests.fakes import World

ADMIN = uuid.uuid4()
PRICE_SENTINEL = Decimal("876543.21")


@pytest.fixture
def world() -> World:
    return World()


def stock_list(*rows: str) -> bytes:
    return ("Item,Brand,Quantity,Price\n" + "".join(f"{r}\n" for r in rows)).encode()


# --- Data entry form ---------------------------------------------------------------------


async def test_entry_creates_brand_bearing_and_option_without_supplier(world: World) -> None:
    row, created = await world.catalog_admin_service().save_entry(
        bearing_number="6014-2Z NKE", brand="NKE", city="lahore", qty=14, price=Decimal(4000)
    )
    assert created is True
    assert (row.bearing_number, row.brand_name, row.supplier_name) == ("6014-2Z", "NKE", None)
    assert (row.qty, row.price, row.option.city) == (14, Decimal(4000), "Lahore")


async def test_entry_updates_the_same_option_and_keeps_blank_fields(world: World) -> None:
    service = world.catalog_admin_service()
    first, _ = await service.save_entry(
        bearing_number="6014-2Z", brand="NKE", qty=14, price=Decimal(4000)
    )
    again, created = await service.save_entry(bearing_number="6014-2Z NKE", brand="nke", qty=9)
    assert created is False
    assert again.option.id == first.option.id
    assert (again.qty, again.price) == (9, Decimal(4000))  # blank price kept
    assert len(world.catalog.options) == 1 and len(world.catalog.brands) == 1


async def test_entry_refuses_an_inactive_brand(world: World) -> None:
    brand = await world.brand("OLD")
    await world.catalog_admin_service().update_brand(brand.id, {"is_active": False})
    with pytest.raises(ConflictError) as exc:
        await world.catalog_admin_service().save_entry(bearing_number="6205", brand="old")
    assert exc.value.code == "brand_inactive"


async def test_stock_and_price_edit_separately(world: World) -> None:
    service = world.catalog_admin_service()
    row, _ = await service.save_entry(bearing_number="6205", brand="SKF", qty=3, price=Decimal(5))
    row = await service.set_stock(row.option.id, None, ADMIN, price=Decimal(6), set_price=True)
    assert (row.qty, row.price) == (3, Decimal(6))
    row = await service.set_stock(row.option.id, 8, ADMIN)
    assert (row.qty, row.price) == (8, Decimal(6))
    row = await service.set_stock(row.option.id, None, ADMIN, price=None, set_price=True)
    assert (row.qty, row.price) == (8, None)


# --- Customers: search, no supplier, no price --------------------------------------------


async def test_search_by_number_and_brand_finds_only_that_brand(world: World) -> None:
    service = world.catalog_admin_service()
    await service.save_entry(bearing_number="6014-2Z-C3 NKE", brand="NKE", qty=46)
    await service.save_entry(bearing_number="6014-2Z-C3 SKF", brand="SKF", qty=5)
    await service.save_entry(bearing_number="6014 NKE", brand="NKE", qty=7)
    catalog = world.catalog_service()

    def cards(result: object) -> list[tuple[str, str]]:
        return [(i.bearing_number, i.brand_name) for i in result.items]  # type: ignore[attr-defined]

    assert cards(await catalog.search(q="6014-2Z-C3 NKE")) == [("6014-2Z-C3", "NKE")]
    assert cards(await catalog.search(q="nke 6014-2Z-C3")) == [("6014-2Z-C3", "NKE")]
    both = cards(await catalog.search(q="6014-2Z-C3"))
    assert sorted(both) == [("6014-2Z-C3", "NKE"), ("6014-2Z-C3", "SKF")]
    assert len((await catalog.search(q="6014")).items) == 3


async def test_option_without_supplier_can_be_checked_and_quoted(world: World) -> None:
    row, _ = await world.catalog_admin_service().save_entry(
        bearing_number="6014-2Z", brand="NKE", qty=14, price=PRICE_SENTINEL
    )
    customer = await world.active_customer()
    result = await world.quote_service().create_quote(
        customer_id=customer.id,
        option_id=row.option.id,
        quantity=5,
        idempotency_key="k1",
        channel="app",
        reply_via="email",
    )
    assert result.quote.supplier_id is None and result.quote.snapshot_supplier is None
    assert result.quote.is_backorder is False
    [message] = list(world.quotes.outbox.values())
    assert "Supplier" in message.payload["body_text"]
    assert str(PRICE_SENTINEL) not in str(message.payload)


async def test_customer_search_output_never_contains_price(world: World) -> None:
    await world.catalog_admin_service().save_entry(
        bearing_number="6205", brand="SKF", qty=1, price=PRICE_SENTINEL
    )
    result = await world.catalog_service().search(q="6205")
    payload = [BearingListingCustomerOut.from_row(i).model_dump_json() for i in result.items]
    assert payload
    assert_no_stock_leak(*payload)
    assert all("876543" not in p for p in payload)


# --- Import of the stock list ------------------------------------------------------------


async def test_stock_list_import_creates_brands_and_revert_removes_them(world: World) -> None:
    service = world.catalog_import_service()
    preview = await service.preview(
        data=stock_list(
            "6014-2Z NKE,NKE,14,4000", "NU208ECJ SKF,SKF,1,", "6014-2Z-C3 NKE,NKE,46,3850"
        ),
        filename="list.csv",
        admin_id=ADMIN,
    )
    assert preview.rows_error == 0, preview.error_report
    assert preview.summary["brands_created"] == 2
    assert world.catalog.brands == {}  # preview changes nothing

    applied = await service.apply(preview.id)
    assert applied.status == "applied"
    numbers = sorted(b.number for b in world.catalog.bearings.values())
    assert numbers == ["6014-2Z", "6014-2Z-C3", "NU208ECJ"]
    prices = sorted(str(s.price) for s in world.catalog.stock.values())
    assert prices == ["3850.00", "4000.00", "None"]
    assert all(o.supplier_id is None for o in world.catalog.options.values())

    await service.revert(applied.id)
    assert world.catalog.options == {} and world.catalog.brands == {}


async def test_reimport_updates_prices_without_duplicates_and_revert_restores(
    world: World,
) -> None:
    service = world.catalog_import_service()
    first = await service.preview(
        data=stock_list("6014-2Z NKE,NKE,14,4000"), filename="a.csv", admin_id=ADMIN
    )
    await service.apply(first.id)
    second = await service.preview(
        data=stock_list("6014-2Z NKE,NKE,10,4200"), filename="b.csv", admin_id=ADMIN
    )
    assert second.summary["options_created"] == 0
    assert (second.summary["stock_updated"], second.summary["prices_updated"]) == (1, 1)
    applied = await service.apply(second.id)
    [stock] = world.catalog.stock.values()
    assert (stock.qty, stock.price) == (10, Decimal("4200.00"))

    await service.revert(applied.id)
    [stock] = world.catalog.stock.values()
    assert (stock.qty, stock.price) == (14, Decimal("4000.00"))
    assert len(world.catalog.brands) == 1  # created by the first import, still used
