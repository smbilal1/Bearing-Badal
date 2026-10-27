import uuid

import pytest

from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.modules.catalog.normalize import normalize_city
from app.modules.suppliers.admin_service import NewSupplierEmail
from tests.fakes import World


@pytest.fixture
def world() -> World:
    return World()


# --- Brands and suppliers ----------------------------------------------------------------


async def test_brand_names_are_unique_case_insensitively(world: World) -> None:
    service = world.catalog_admin_service()
    brand = await service.create_brand("  SKF  ")
    assert brand.name == "SKF"
    with pytest.raises(ConflictError):
        await service.create_brand("skf")
    other = await service.create_brand("FAG")
    with pytest.raises(ConflictError):
        await service.update_brand(other.id, {"name": "Skf"})


async def test_brand_update_rejects_unknown_fields_and_null_flags(world: World) -> None:
    brand = await world.brand()
    service = world.catalog_admin_service()
    with pytest.raises(InvalidInputError):
        await service.update_brand(brand.id, {"id": uuid.uuid4()})
    with pytest.raises(InvalidInputError):
        await service.update_brand(brand.id, {"is_active": None})
    updated = await service.update_brand(brand.id, {"is_active": False})
    assert updated.is_active is False


async def test_supplier_with_emails(world: World) -> None:
    service = world.supplier_admin_service()
    supplier, emails = await service.create(
        name="KBH",
        emails=[NewSupplierEmail("sales@kbh.example"), NewSupplierEmail("boss@kbh.example", "cc")],
    )
    assert [(e.email, e.kind) for e in emails] == [
        ("sales@kbh.example", "to"),
        ("boss@kbh.example", "cc"),
    ]
    with pytest.raises(ConflictError):
        await service.add_email(supplier.id, "SALES@kbh.example")
    with pytest.raises(InvalidInputError):
        await service.add_email(supplier.id, "x@kbh.example", kind="bcc")

    updated = await service.update_email(supplier.id, emails[0].id, is_active=False)
    assert updated.is_active is False
    with pytest.raises(NotFoundError):
        await service.update_email(uuid.uuid4(), emails[0].id, kind="cc")


async def test_supplier_rename_conflict(world: World) -> None:
    service = world.supplier_admin_service()
    await service.create(name="KBH")
    other, _ = await service.create(name="Lahore Bearings")
    with pytest.raises(ConflictError):
        await service.update(other.id, {"name": "kbh"})


# --- Bearings ----------------------------------------------------------------------------


async def test_bearing_number_is_normalised_and_unique(world: World) -> None:
    service = world.catalog_admin_service()
    bearing = await service.create_bearing("  6205-2RS ", "Deep groove ball bearing")
    assert (bearing.number, bearing.number_normalized) == ("6205-2RS", "62052RS")
    with pytest.raises(ConflictError):
        await service.create_bearing("6205 2rs")
    with pytest.raises(InvalidInputError):
        await service.create_bearing("--")


async def test_bearing_renumber_recomputes_normalized(world: World) -> None:
    service = world.catalog_admin_service()
    bearing = await service.create_bearing("6205")
    other = await service.create_bearing("6206")
    updated = await service.update_bearing(bearing.id, {"number": "6205-ZZ", "description": None})
    assert updated.number_normalized == "6205ZZ"
    with pytest.raises(ConflictError):
        await service.update_bearing(other.id, {"number": "6205 zz"})


async def test_admin_search_finds_formatting_variants_and_inactive(world: World) -> None:
    service = world.catalog_admin_service()
    active = await service.create_bearing("6205-2RS")
    inactive = await service.create_bearing("6205-ZZ")
    await service.update_bearing(inactive.id, {"is_active": False})

    items, total = await service.search_bearings(q="6205 2rs")
    assert [b.id for b in items] == [active.id] and total == 1
    items, _ = await service.search_bearings(q="6205")
    assert {b.id for b in items} == {active.id, inactive.id}
    items, _ = await service.search_bearings(q="6205", is_active=True)
    assert [b.id for b in items] == [active.id]


# --- Options and stock -------------------------------------------------------------------


async def test_option_is_created_with_its_stock_row(world: World) -> None:
    brand, supplier = await world.brand(), await world.supplier()
    service = world.catalog_admin_service()
    bearing = await service.create_bearing("6205")
    row = await service.create_option(
        bearing_id=bearing.id, brand_id=brand.id, supplier_id=supplier.id, type="2RS", qty=40
    )
    assert row.qty == 40 and row.brand_name == "SKF"
    assert world.catalog.stock[row.option.id].qty == 40

    with pytest.raises(ConflictError):
        await service.create_option(
            bearing_id=bearing.id, brand_id=brand.id, supplier_id=supplier.id, type="2RS"
        )
    # Same bearing/brand/supplier with another type is a different option.
    assert await service.create_option(
        bearing_id=bearing.id, brand_id=brand.id, supplier_id=supplier.id
    )


async def test_option_requires_existing_references(world: World) -> None:
    brand, supplier = await world.brand(), await world.supplier()
    service = world.catalog_admin_service()
    bearing = await service.create_bearing("6205")
    for bearing_id, brand_id, supplier_id in (
        (uuid.uuid4(), brand.id, supplier.id),
        (bearing.id, uuid.uuid4(), supplier.id),
        (bearing.id, brand.id, uuid.uuid4()),
    ):
        with pytest.raises(NotFoundError):
            await service.create_option(
                bearing_id=bearing_id, brand_id=brand_id, supplier_id=supplier_id
            )


async def test_set_stock_validates_and_records_the_admin(world: World) -> None:
    brand, supplier = await world.brand(), await world.supplier()
    service = world.catalog_admin_service()
    bearing = await service.create_bearing("6205")
    row = await service.create_option(
        bearing_id=bearing.id, brand_id=brand.id, supplier_id=supplier.id
    )
    admin_id = uuid.uuid4()
    updated = await service.set_stock(row.option.id, 12, admin_id)
    assert updated.qty == 12
    assert world.catalog.stock[row.option.id].updated_by == admin_id
    with pytest.raises(InvalidInputError):
        await service.set_stock(row.option.id, -1, admin_id)
    with pytest.raises(NotFoundError):
        await service.set_stock(uuid.uuid4(), 1, admin_id)


async def test_update_option_can_move_supplier_and_deactivate(world: World) -> None:
    brand, supplier = await world.brand(), await world.supplier()
    other_supplier = await world.supplier("Lahore Bearings")
    service = world.catalog_admin_service()
    bearing = await service.create_bearing("6205")
    row = await service.create_option(
        bearing_id=bearing.id, brand_id=brand.id, supplier_id=supplier.id
    )
    updated = await service.update_option(
        row.option.id, {"supplier_id": other_supplier.id, "is_active": False, "type": " ZZ "}
    )
    assert updated.supplier_name == "Lahore Bearings"
    assert (updated.option.is_active, updated.option.type) == (False, "ZZ")
    with pytest.raises(InvalidInputError):
        await service.update_option(row.option.id, {"bearing_id": uuid.uuid4()})


async def test_bearing_detail_lists_all_options_with_stock(world: World) -> None:
    brand, supplier = await world.brand(), await world.supplier()
    service = world.catalog_admin_service()
    bearing = await service.create_bearing("6205")
    first = await service.create_option(
        bearing_id=bearing.id, brand_id=brand.id, supplier_id=supplier.id, qty=3
    )
    await service.update_option(first.option.id, {"is_active": False})
    await service.create_option(
        bearing_id=bearing.id, brand_id=brand.id, supplier_id=supplier.id, type="ZZ", qty=4
    )
    _, options = await service.bearing_detail(bearing.id)
    assert sorted(o.qty for o in options) == [3, 4]


async def test_option_city_is_cleaned_and_can_be_cleared() -> None:
    world = World()
    row = await world.option()
    service = world.catalog_admin_service()
    updated = await service.update_option(row.option.id, {"city": "  rawal   pindi "})
    assert updated.option.city == "Rawal Pindi"
    cleared = await service.update_option(row.option.id, {"city": ""})
    assert cleared.option.city is None


@pytest.mark.parametrize(
    ("raw", "stored"),
    [
        ("LAHORE", "Lahore"),
        ("  rawal   pindi ", "Rawal Pindi"),
        ("d.i. khan", "D.I. Khan"),
        ("   ", None),
        (None, None),
    ],
)
def test_city_normalisation(raw: str | None, stored: str | None) -> None:
    assert normalize_city(raw) == stored
