"""Import preview -> apply -> revert with in-memory repositories."""

import uuid

import pytest

from app.core.exceptions import ConflictError, InvalidInputError
from tests.fakes import World

ADMIN = uuid.uuid4()
HEADER = "bearing_number,brand,supplier,type,supplier_part_no,stock,description,active\n"


@pytest.fixture
async def world() -> World:
    world = World()
    await world.brand("SKF")
    await world.brand("FAG")
    await world.supplier("KBH")
    return world


def csv(*lines: str) -> bytes:
    return (HEADER + "".join(f"{line}\n" for line in lines)).encode()


async def apply_file(world: World, *lines: str) -> uuid.UUID:
    service = world.catalog_import_service()
    preview = await service.preview(data=csv(*lines), filename="c.csv", admin_id=ADMIN)
    applied = await service.apply(preview.id)
    assert applied.status == "applied", applied.error_report
    return applied.id


def option_by_type(world: World, type_: str | None) -> uuid.UUID:
    return next(o.id for o in world.catalog.options.values() if o.type == type_)


async def test_preview_changes_nothing_and_reports_counts(world: World) -> None:
    record = await world.catalog_import_service().preview(
        data=csv("6205-2RS,SKF,KBH,2RS,,10,,", "6205-2RS,FAG,KBH,2RS,,5,,", "6206,SKF,Nope,,,1,,"),
        filename="c.csv",
        admin_id=ADMIN,
    )
    assert (record.status, record.rows_total, record.rows_ok, record.rows_error) == (
        "previewed",
        3,
        2,
        1,
    )
    assert record.summary["bearings_created"] == 1
    assert record.summary["options_created"] == 2
    assert record.error_report == [
        {
            "line": 4,
            "column": "supplier",
            "message": "Supplier 'Nope' does not exist. Create it first.",
        }
    ]
    assert world.catalog.bearings == {} and world.catalog.options == {}


async def test_apply_creates_catalog_with_stock(world: World) -> None:
    await apply_file(
        world, "6205-2RS,SKF,KBH,2RS,P-1,10,Deep groove,", "6205 2rs,FAG,KBH,2RS,,,,no"
    )
    [bearing] = world.catalog.bearings.values()
    assert (bearing.number, bearing.description) == ("6205-2RS", "Deep groove")
    options = list(world.catalog.options.values())
    assert len(options) == 2
    stock = {world.catalog.brands[o.brand_id].name: world.catalog.stock[o.id].qty for o in options}
    assert stock == {"SKF": 10, "FAG": 0}
    assert {world.catalog.brands[o.brand_id].name: o.is_active for o in options} == {
        "SKF": True,
        "FAG": False,
    }
    assert all(world.catalog.stock[o.id].updated_by is None for o in options)
    assert world.catalog.import_locks == 1


async def test_cannot_apply_twice_or_with_errors(world: World) -> None:
    service = world.catalog_import_service()
    import_id = await apply_file(world, "6205,SKF,KBH,,,1,,")
    with pytest.raises(ConflictError) as exc:
        await service.apply(import_id)
    assert exc.value.code == "import_not_previewed"

    bad = await service.preview(data=csv("6205,SKF,Nope,,,1,,"), filename="c.csv", admin_id=ADMIN)
    with pytest.raises(ConflictError) as exc:
        await service.apply(bad.id)
    assert exc.value.code == "import_has_errors"


async def test_apply_fails_cleanly_if_catalog_changed_since_preview(world: World) -> None:
    service = world.catalog_import_service()
    preview = await service.preview(
        data=csv("6205,FAG,KBH,,,1,,"), filename="c.csv", admin_id=ADMIN
    )
    fag = next(b for b in world.catalog.brands.values() if b.name == "FAG")
    await world.catalog_admin_service().update_brand(fag.id, {"is_active": False})

    result = await service.apply(preview.id)
    assert result.status == "failed"
    assert result.error_report[0]["column"] == "brand"
    assert world.catalog.options == {}


async def test_revert_restores_previous_values_and_removes_created_rows(world: World) -> None:
    await apply_file(world, "6205,SKF,KBH,2RS,P-1,10,Original,")
    existing = option_by_type(world, "2RS")

    second = await apply_file(
        world,
        "6205,SKF,KBH,2RS,P-2,99,Changed,no",  # update existing
        "6205,SKF,KBH,ZZ,,7,,",  # new option on existing bearing
        "7000,FAG,KBH,,,3,,",  # new bearing
    )
    assert world.catalog.stock[existing].qty == 99
    created = option_by_type(world, "ZZ")

    reverted = await world.catalog_import_service().revert(second)
    assert reverted.status == "reverted"
    option = world.catalog.options[existing]
    assert (option.supplier_part_no, option.is_active) == ("P-1", True)
    assert world.catalog.stock[existing].qty == 10
    [bearing_6205] = [b for b in world.catalog.bearings.values() if b.number == "6205"]
    assert bearing_6205.description == "Original"
    assert created not in world.catalog.options and created not in world.catalog.stock
    assert [b.number for b in world.catalog.bearings.values()] == ["6205"]


async def test_only_the_latest_applied_import_can_be_reverted(world: World) -> None:
    service = world.catalog_import_service()
    first = await apply_file(world, "6205,SKF,KBH,,,1,,")
    world.clock.advance(minutes=1)
    second = await apply_file(world, "6205,SKF,KBH,,,2,,")

    with pytest.raises(ConflictError) as exc:
        await service.revert(first)
    assert exc.value.code == "import_not_latest"

    await service.revert(second)
    await service.revert(first)  # now the latest applied
    with pytest.raises(ConflictError):
        await service.revert(first)
    assert world.catalog.options == {} and world.catalog.bearings == {}


async def test_reimport_after_revert_is_visible_to_customers(world: World) -> None:
    lines = ("7000,SKF,KBH,,,3,,",)
    service = world.catalog_import_service()
    await service.revert(await apply_file(world, *lines))
    await apply_file(world, *lines)

    items, _ = await world.catalog_admin_service().catalog.search_bearings(
        q="7000", active_only=True, offset=0, limit=10
    )
    assert [b.number for b in items] == ["7000"]


async def test_revert_deactivates_created_rows_that_are_referenced(world: World) -> None:
    import_id = await apply_file(world, "7000,SKF,KBH,,,3,,")
    world.catalog.referenced = True  # e.g. a quote points at the option (B4)
    await world.catalog_import_service().revert(import_id)
    [option] = world.catalog.options.values()
    [bearing] = world.catalog.bearings.values()
    assert (option.is_active, bearing.is_active) == (False, False)


async def test_bad_file_is_rejected_before_anything_is_stored(world: World) -> None:
    with pytest.raises(InvalidInputError):
        await world.catalog_import_service().preview(
            data=b"just,some,columns\n1,2,3\n", filename="c.csv", admin_id=ADMIN
        )
    assert world.catalog.imports == {}


async def test_city_is_imported_cleaned_and_blank_keeps_it(world: World) -> None:
    service = world.catalog_import_service()
    header = "bearing_number,brand,supplier,city,stock\n"
    preview = await service.preview(
        data=(header + "6205,SKF,KBH,  lahore ,5\n").encode(), filename="c.csv", admin_id=ADMIN
    )
    await service.apply(preview.id)
    [option] = world.catalog.options.values()
    assert option.city == "Lahore"

    world.clock.advance(minutes=1)
    preview = await service.preview(
        data=(header + "6205,SKF,KBH,,6\n").encode(), filename="c.csv", admin_id=ADMIN
    )
    await service.apply(preview.id)
    assert option.city == "Lahore"  # blank keeps the current value

    world.clock.advance(minutes=1)
    preview = await service.preview(
        data=(header + "6205,SKF,KBH,KARACHI,6\n").encode(), filename="c.csv", admin_id=ADMIN
    )
    changed = await service.apply(preview.id)
    assert option.city == "Karachi"
    await service.revert(changed.id)
    assert option.city == "Lahore"


async def test_reverting_an_import_from_before_cities_keeps_the_city(world: World) -> None:
    """Snapshots written before 2026-10-27 have no city: revert must not clear it."""
    await apply_file(world, "6205,SKF,KBH,2RS,P-1,10,,")
    world.clock.advance(minutes=1)
    second = await apply_file(world, "6205,SKF,KBH,2RS,P-2,10,,")
    record = await world.catalog_import_service().get(second)
    assert record.snapshot is not None
    for option_snapshot in record.snapshot["options"]:
        del option_snapshot["city"]  # as an old snapshot looks
    option = world.catalog.options[option_by_type(world, "2RS")]
    option.city = "Lahore"  # set by hand since

    await world.catalog_import_service().revert(second)
    assert (option.supplier_part_no, option.city) == ("P-1", "Lahore")
