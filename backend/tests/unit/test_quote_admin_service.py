from datetime import timedelta

import pytest

from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.modules.quotes.models import QuoteRequest
from app.modules.quotes.repository import QuoteFilters
from tests.fakes import World


@pytest.fixture
def world() -> World:
    return World()


async def quote(world: World, key: str = "k1", email: str = "acme@example.com") -> QuoteRequest:
    customer = await world.customers.get_by_email(email) or await world.active_customer(email=email)
    option = next(iter(world.catalog.options.values()), None)
    option_id = option.id if option else (await world.option()).option.id
    result = await world.quote_service().create_quote(
        customer_id=customer.id,
        option_id=option_id,
        quantity=3,
        idempotency_key=key,
        channel="app",
        reply_via="email",
    )
    return result.quote


async def test_status_lifecycle_is_recorded_and_attributed(world: World) -> None:
    admin = await world.admin()
    q = await quote(world)
    service = world.quote_admin_service()

    world.clock.advance(hours=1)
    detail = await service.change_status(q.id, "quoted", admin_id=admin.id, note=" Sent price ")
    assert detail.row.quote.status == "quoted"
    assert detail.row.quote.quoted_at == world.clock()
    world.clock.advance(hours=1)
    detail = await service.change_status(q.id, "closed", admin_id=admin.id)
    assert detail.row.quote.closed_at == world.clock()

    steps = [(h.from_status, h.to_status, h.changed_by_admin_id, h.note) for h in detail.history]
    assert steps == [
        (None, "requested", None, None),
        ("requested", "quoted", admin.id, "Sent price"),
        ("quoted", "closed", admin.id, None),
    ]
    assert [e.kind for e in detail.emails] == ["quote_internal"]


async def test_invalid_transitions_are_conflicts(world: World) -> None:
    admin = await world.admin()
    q = await quote(world)
    service = world.quote_admin_service()
    with pytest.raises(ConflictError) as exc:
        await service.change_status(q.id, "closed", admin_id=admin.id)
    assert exc.value.code == "invalid_status_transition"
    with pytest.raises(ConflictError) as exc:
        await service.change_status(q.id, "requested", admin_id=admin.id)
    assert exc.value.code == "status_unchanged"

    await service.change_status(q.id, "cancelled", admin_id=admin.id)
    with pytest.raises(ConflictError):
        await service.change_status(q.id, "quoted", admin_id=admin.id)
    with pytest.raises(InvalidInputError):
        await service.change_status(q.id, "bogus", admin_id=admin.id)
    with pytest.raises(NotFoundError):
        await service.detail(world.customers.rows[q.customer_id].id)


async def test_filters_and_search(world: World) -> None:
    admin = await world.admin()
    first = await quote(world, key="a")
    world.clock.advance(days=1)
    second = await quote(world, key="b", email="beta@example.com")
    service = world.quote_admin_service()
    await service.change_status(second.id, "quoted", admin_id=admin.id)

    async def ids(**filters: object) -> list[str]:
        items, _ = await service.search(QuoteFilters(**filters))  # type: ignore[arg-type]
        return [r.quote.reference for r in items]

    assert await ids() == [second.reference, first.reference]  # newest first
    assert await ids(status="quoted") == [second.reference]
    assert await ids(customer_id=first.customer_id) == [first.reference]
    world.customers.rows[second.customer_id].company_name = "Beta Bearings"
    assert await ids(q="beta bear") == [second.reference]
    assert await ids(q="6205") == [second.reference, first.reference]
    assert await ids(q=second.reference.lower()) == [second.reference]
    assert await ids(created_from=first.created_at + timedelta(hours=1)) == [second.reference]
    assert await ids(channel="whatsapp") == []
    with pytest.raises(InvalidInputError):
        await ids(status="bogus")
    with pytest.raises(InvalidInputError):
        await ids(created_from=second.created_at, created_to=first.created_at)
