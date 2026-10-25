import uuid

import pytest

from app.core.exceptions import InvalidInputError, NotFoundError, RateLimitedError
from tests.br1 import STOCK_SENTINEL
from tests.fakes import World


@pytest.fixture
def world() -> World:
    return World()


async def check(world: World, customer_id: uuid.UUID, option_id: uuid.UUID, qty: int) -> bool:
    return await world.availability_service().check(
        customer_id=customer_id, option_id=option_id, quantity=qty, channel="app"
    )


async def test_available_up_to_the_stock_level(world: World) -> None:
    customer = await world.active_customer()
    option = await world.option(stock=80)
    assert await check(world, customer.id, option.option.id, 50) is True
    assert await check(world, customer.id, option.option.id, 80) is True
    assert await check(world, customer.id, option.option.id, 100) is False


async def test_every_check_is_recorded_without_exposing_stock(world: World) -> None:
    customer = await world.active_customer()
    option = await world.option(stock=STOCK_SENTINEL)
    await check(world, customer.id, option.option.id, 5)
    [record] = world.quotes.checks
    assert record["quantity"] == 5
    assert record["is_available"] is True
    assert record["channel"] == "app"
    assert record["source"] == "check"
    assert STOCK_SENTINEL not in record.values()


async def test_missing_stock_row_means_not_available(world: World) -> None:
    customer = await world.active_customer()
    option = await world.option(stock=10)
    world.catalog.stock.pop(option.option.id)
    assert await check(world, customer.id, option.option.id, 1) is False


@pytest.mark.parametrize("qty", [0, -1, 100_001])
async def test_quantity_bounds(world: World, qty: int) -> None:
    customer = await world.active_customer()
    option = await world.option()
    with pytest.raises(InvalidInputError) as exc:
        await check(world, customer.id, option.option.id, qty)
    assert exc.value.code == "invalid_quantity"


async def test_inactive_or_unknown_options_are_not_found(world: World) -> None:
    customer = await world.active_customer()
    option = await world.option()
    await world.catalog_admin_service().update_option(option.option.id, {"is_active": False})
    for option_id in (option.option.id, uuid.uuid4()):
        with pytest.raises(NotFoundError):
            await check(world, customer.id, option_id, 1)
    assert world.quotes.checks == []  # not counted, not recorded


async def test_inactive_brand_hides_the_option(world: World) -> None:
    customer = await world.active_customer()
    option = await world.option()
    await world.catalog_admin_service().update_brand(option.option.brand_id, {"is_active": False})
    with pytest.raises(NotFoundError):
        await check(world, customer.id, option.option.id, 1)


async def test_per_option_daily_limit(world: World) -> None:
    """FR-AV-4: binary-searching the stock of one option runs out of checks quickly."""
    customer = await world.active_customer()
    option = await world.option(stock=40)
    other = await world.option(number="6206")
    for qty in range(1, world.availability_policy.checks_per_option_per_day + 1):
        await check(world, customer.id, option.option.id, qty)
    with pytest.raises(RateLimitedError) as exc:
        await check(world, customer.id, option.option.id, 20)
    assert exc.value.code == "availability_limit_reached"
    assert str(STOCK_SENTINEL) not in exc.value.message

    # Other options and other customers are unaffected; the budget resets the next day.
    assert await check(world, customer.id, other.option.id, 1) is True
    someone_else = await world.active_customer(email="other@example.com")
    assert await check(world, someone_else.id, option.option.id, 1) is True
    world.clock.advance(days=1)
    assert await check(world, customer.id, option.option.id, 1) is True


async def test_overall_daily_limit(world: World) -> None:
    customer = await world.active_customer()
    options = [await world.option(number=f"62{i:02d}") for i in range(5)]
    limit = world.availability_policy.checks_per_day
    for i in range(limit):
        await check(world, customer.id, options[i % len(options)].option.id, 1)
    with pytest.raises(RateLimitedError):
        await check(world, customer.id, options[0].option.id, 1)
