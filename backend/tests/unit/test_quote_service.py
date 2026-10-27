import uuid

import pytest
from uuid_utils.compat import uuid7

from app.core.exceptions import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    RateLimitedError,
)
from app.modules.catalog.admin_repository import OptionAdminRow
from app.modules.customers.models import Customer
from app.modules.quotes.models import QuoteRequest
from app.modules.quotes.service import NO_INBOX, CreatedQuote, ReplyVia
from app.modules.quotes.status import can_transition, format_reference
from tests.br1 import STOCK_SENTINEL, assert_no_stock_leak
from tests.fakes import BUSINESS_INBOX, World


@pytest.fixture
def world() -> World:
    return World()


async def create(
    world: World,
    customer: Customer,
    option: OptionAdminRow,
    qty: int = 10,
    key: str = "key-1",
    note: str | None = None,
    reply_via: ReplyVia = "email",
    order_consent: bool = False,
) -> CreatedQuote:
    return await world.quote_service().create_quote(
        customer_id=customer.id,
        option_id=option.option.id,
        quantity=qty,
        idempotency_key=key,
        channel="app",
        reply_via=reply_via,
        order_consent=order_consent,
        note=note,
    )


@pytest.mark.parametrize(
    ("n", "expected"),
    [
        (1, "QR-000001"),
        (999_999, "QR-999999"),
        (1_000_000, "QR-1000000"),
        (1_234_567, "QR-1234567"),
    ],
)
def test_reference_format_never_truncates(n: int, expected: str) -> None:
    assert format_reference(n) == expected


def test_status_transitions() -> None:
    assert can_transition("requested", "quoted")
    assert can_transition("requested", "cancelled")
    assert can_transition("quoted", "closed")
    assert not can_transition("requested", "closed")
    assert not can_transition("closed", "requested")
    assert not can_transition("cancelled", "quoted")


async def test_create_quote_snapshots_and_emails_only_the_business_inbox(
    world: World,
) -> None:
    customer = await world.active_customer()
    option = await world.option(stock=STOCK_SENTINEL)

    result = await create(world, customer, option, qty=12, note="  Need by Friday ")
    quote = result.quote

    assert result.created is True
    assert quote.reference == "QR-000001"
    assert quote.status == "requested"
    assert quote.is_backorder is False
    assert quote.supplier_id == option.option.supplier_id
    assert (quote.snapshot_bearing_number, quote.snapshot_brand, quote.snapshot_type) == (
        "6205-2RS",
        "SKF",
        "2RS",
    )
    assert quote.snapshot_supplier == "Karachi Bearing House"
    assert quote.customer_note == "Need by Friday"
    assert (quote.reply_via, quote.reply_to) == ("email", "acme@example.com")

    [history] = world.quotes.history
    assert (history.from_status, history.to_status, history.changed_by_admin_id) == (
        None,
        "requested",
        None,
    )
    # The re-check is recorded and counted as a quote-time check (FR-Q-2).
    [check] = world.quotes.checks
    assert check["source"] == "quote"

    # Changed 2026-10-25: one email, to the business inbox; suppliers are not emailed.
    [message] = world.quotes.outbox.values()
    assert (message.kind, message.status, message.quote_id) == (
        "quote_internal",
        "pending",
        quote.id,
    )
    assert message.payload["to"] == [BUSINESS_INBOX]
    assert message.payload["subject"].startswith("Quote request QR-000001")
    body = message.payload["body_text"]
    for text in ("Acme Traders", "6205-2RS", "Need by Friday", "Email: acme@example.com"):
        assert text in body
    assert "In stock" in body
    assert_no_stock_leak(message.payload)  # BR-1


async def test_unavailable_quantity_needs_the_customers_consent(world: World) -> None:
    """Not in stock: refused unless the customer agreed that we order it. The client never says
    whether it is available; the server checks."""
    customer = await world.active_customer()
    option = await world.option(stock=5)
    with pytest.raises(ConflictError) as exc:
        await create(world, customer, option, qty=6)
    assert exc.value.code == "order_consent_required"
    assert world.quotes.quotes == {} and world.quotes.outbox == {}


async def test_refused_request_still_uses_the_check_budget(world: World) -> None:
    """The refused re-check is committed, not rolled back: otherwise quote requests without
    consent would be a free, unlimited stock probe (BR-1, FR-AV-4)."""
    customer = await world.active_customer()
    option = await world.option(stock=5)
    limit = world.availability_policy.checks_per_option_per_day
    commits = world.uow.commits
    for i in range(limit):
        with pytest.raises(ConflictError):
            await create(world, customer, option, qty=6, key=f"k{i}")
    assert len(world.quotes.checks) == limit
    assert world.uow.commits == commits + limit
    with pytest.raises(RateLimitedError):
        await create(world, customer, option, qty=6, key="one-more", order_consent=True)


async def test_order_request_with_consent(world: World) -> None:
    customer = await world.active_customer()
    option = await world.option(stock=5)
    quote = (await create(world, customer, option, qty=6, order_consent=True)).quote
    assert quote.is_backorder is True
    [message] = world.quotes.outbox.values()
    assert message.payload["subject"].startswith("Order request QR-000001")
    body = message.payload["body_text"]
    assert "agreed that we order it" in body and "Not in stock" in body
    assert_no_stock_leak(message.payload)


async def test_consent_is_ignored_when_in_stock(world: World) -> None:
    customer = await world.active_customer()
    option = await world.option(stock=5)
    quote = (await create(world, customer, option, qty=5, order_consent=True)).quote
    assert quote.is_backorder is False


async def test_whatsapp_reply_goes_to_the_customers_phone(world: World) -> None:
    customer = await world.active_customer(phone="+923001234567")
    option = await world.option()
    quote = (await create(world, customer, option, reply_via="whatsapp")).quote
    assert (quote.reply_via, quote.reply_to) == ("whatsapp", "+923001234567")
    [message] = world.quotes.outbox.values()
    assert "(reply via WhatsApp)" in message.payload["subject"]
    assert "WhatsApp: +923001234567" in message.payload["body_text"]


async def test_whatsapp_reply_needs_a_phone_number(world: World) -> None:
    customer = await world.active_customer()  # admin-created without a phone
    option = await world.option()
    with pytest.raises(InvalidInputError) as exc:
        await create(world, customer, option, reply_via="whatsapp")
    assert exc.value.code == "phone_required"
    assert world.quotes.checks == []  # refused before the stock check


async def test_unknown_reply_channel_is_rejected(world: World) -> None:
    customer = await world.active_customer()
    option = await world.option()
    with pytest.raises(InvalidInputError) as exc:
        await create(world, customer, option, reply_via="sms")  # type: ignore[arg-type]
    assert exc.value.code == "invalid_reply_via"


async def test_retry_with_the_same_key_returns_the_original(world: World) -> None:
    customer = await world.active_customer()
    option = await world.option()
    first = await create(world, customer, option)
    again = await create(world, customer, option)

    assert again.created is False
    assert again.quote.id == first.quote.id
    assert len(world.quotes.quotes) == 1
    assert len(world.quotes.outbox) == 1
    assert len(world.quotes.checks) == 1  # a retry does not use the check budget


async def test_same_key_for_a_different_request_is_a_conflict(world: World) -> None:
    customer = await world.active_customer()
    option = await world.option()
    await create(world, customer, option, qty=10)
    with pytest.raises(ConflictError) as exc:
        await create(world, customer, option, qty=11)
    assert exc.value.code == "idempotency_key_reused"
    customer.phone_e164 = "+923001234567"
    with pytest.raises(ConflictError) as exc:
        await create(world, customer, option, qty=10, reply_via="whatsapp")
    assert exc.value.code == "idempotency_key_reused"


async def test_keys_are_per_customer(world: World) -> None:
    option = await world.option()
    a = await world.active_customer()
    b = await world.active_customer(email="other@example.com")
    qa = await create(world, a, option, key="same")
    qb = await create(world, b, option, key="same")
    assert qa.quote.id != qb.quote.id


async def test_concurrent_duplicate_returns_the_winner(world: World) -> None:
    """Two taps race past the lookup; the unique constraint picks one, the other gets it."""
    customer = await world.active_customer()
    option = await world.option()
    winner = QuoteRequest(
        id=uuid7(),
        reference="QR-000099",
        customer_id=customer.id,
        option_id=option.option.id,
        supplier_id=option.option.supplier_id,
        quantity=10,
        channel="app",
        status="requested",
        is_backorder=False,
        reply_via="email",
        reply_to="acme@example.com",
        idempotency_key="key-1",
        snapshot_bearing_number="6205-2RS",
        snapshot_brand="SKF",
        snapshot_supplier="Karachi Bearing House",
        snapshot_type="2RS",
        created_at=world.clock(),
        updated_at=world.clock(),
    )
    world.quotes.concurrent_winner = winner

    result = await create(world, customer, option)

    assert result.created is False
    assert result.quote.id == winner.id
    assert world.quotes.outbox == {}  # the loser queued nothing


async def test_quote_rechecks_count_toward_the_limit(world: World) -> None:
    """Quotes cannot be used to probe stock beyond the availability budget (FR-AV-4)."""
    customer = await world.active_customer()
    option = await world.option()
    limit = world.availability_policy.checks_per_option_per_day
    for i in range(limit):
        await create(world, customer, option, qty=1, key=f"k{i}")
    with pytest.raises(RateLimitedError):
        await create(world, customer, option, qty=1, key="one-more")


@pytest.mark.parametrize("key", ["", "has space", "x" * 101, "ключ"])
async def test_invalid_idempotency_keys(world: World, key: str) -> None:
    customer = await world.active_customer()
    option = await world.option()
    with pytest.raises(InvalidInputError) as exc:
        await create(world, customer, option, key=key)
    assert exc.value.code == "invalid_idempotency_key"


async def test_inactive_option_cannot_be_quoted(world: World) -> None:
    customer = await world.active_customer()
    option = await world.option()
    await world.catalog_admin_service().update_option(option.option.id, {"is_active": False})
    with pytest.raises(NotFoundError):
        await create(world, customer, option)


async def test_missing_business_inbox_is_visible(world: World) -> None:
    """The quote is never lost: the unaddressed email is stored as failed, visible to admins."""
    world.business_inbox = []
    customer = await world.active_customer()
    option = await world.option()
    await create(world, customer, option)
    internal = next(m for m in world.quotes.outbox.values() if m.kind == "quote_internal")
    assert (internal.status, internal.last_error) == ("failed", NO_INBOX)


async def test_history_is_scoped_to_the_customer(world: World) -> None:
    """BR-5: customer B cannot see customer A's quote, by list or by id."""
    option = await world.option()
    a = await world.active_customer()
    b = await world.active_customer(email="other@example.com")
    quote = (await create(world, a, option)).quote
    service = world.quote_service()

    items, total = await service.list_for_customer(b.id)
    assert (items, total) == ([], 0)
    with pytest.raises(NotFoundError):
        await service.get_for_customer(b.id, quote.id)
    assert (await service.get_for_customer(a.id, quote.id)).id == quote.id
    with pytest.raises(NotFoundError):
        await service.get_for_customer(a.id, uuid.uuid4())


async def test_history_is_newest_first_and_filterable(world: World) -> None:
    customer = await world.active_customer()
    option = await world.option()
    first = (await create(world, customer, option, key="a")).quote
    world.clock.advance(minutes=1)
    second = (await create(world, customer, option, key="b")).quote
    first.status = "quoted"

    items, total = await world.quote_service().list_for_customer(customer.id)
    assert [q.id for q in items] == [second.id, first.id] and total == 2
    quoted, _ = await world.quote_service().list_for_customer(customer.id, status="quoted")
    assert [q.id for q in quoted] == [first.id]
    with pytest.raises(InvalidInputError):
        await world.quote_service().list_for_customer(customer.id, status="bogus")
