"""Outbox worker logic (FR-MAIL-4, acceptance §13 #3): emails survive a provider outage and a
worker crash. SQL-level claiming is covered by test_quote_sql.py and the integration tests."""

import pytest

from app.integrations.email.base import EmailSendError
from app.modules.notifications.models import OutboxMessage
from tests.br1 import STOCK_SENTINEL, assert_no_stock_leak
from tests.fakes import World


@pytest.fixture
def world() -> World:
    return World()


async def queue_quote(world: World, stock: int = 25) -> None:
    """Two quotes, so two emails to the business inbox."""
    customer = await world.active_customer()
    option = await world.option(stock=stock)
    for key in ("k1", "k2"):
        await world.quote_service().create_quote(
            customer_id=customer.id,
            option_id=option.option.id,
            quantity=2,
            idempotency_key=key,
            channel="app",
            reply_via="email",
        )


def rows(world: World) -> list[OutboxMessage]:
    return sorted(world.quotes.outbox.values(), key=lambda m: m.kind)


async def test_sends_and_marks_sent(world: World) -> None:
    await queue_quote(world, stock=STOCK_SENTINEL)
    result = await world.outbox_dispatcher().dispatch_email_batch()

    assert (result.claimed, result.sent) == (2, 2)
    assert [tuple(m.to) for m in world.email.sent] == [("sales@example.com",)] * 2
    for m in rows(world):
        assert m.status == "sent" and m.sent_at == world.clock()
        assert m.provider_message_id and m.locked_until is None
    for message in world.email.sent:
        assert_no_stock_leak(message.subject, message.body_text, message.body_html)

    # Nothing left to do.
    assert (await world.outbox_dispatcher().dispatch_email_batch()).claimed == 0


async def test_provider_outage_retries_with_backoff_then_recovers(world: World) -> None:
    await queue_quote(world)
    world.email.fail_with = EmailSendError("503 from provider")

    result = await world.outbox_dispatcher().dispatch_email_batch()
    assert result.retried == 2
    for m in rows(world):
        assert m.status == "pending" and m.attempts == 1
        assert m.last_error == "503 from provider"
        assert m.next_attempt_at == world.clock() + world.outbox_policy.retry_base

    # Not due yet: nothing is claimed.
    assert (await world.outbox_dispatcher().dispatch_email_batch()).claimed == 0

    world.email.fail_with = None
    world.clock.advance(seconds=30)
    result = await world.outbox_dispatcher().dispatch_email_batch()
    assert result.sent == 2
    assert all(m.status == "sent" and m.last_error is None for m in rows(world))


async def test_backoff_doubles_and_is_capped(world: World) -> None:
    policy = world.outbox_policy
    assert [policy.backoff(n).total_seconds() for n in (1, 2, 3)] == [30, 60, 120]
    assert policy.backoff(50).total_seconds() == 3600


async def test_gives_up_after_max_attempts(world: World) -> None:
    await queue_quote(world)
    world.email.fail_with = EmailSendError("still down")
    for _ in range(world.outbox_policy.max_attempts):
        await world.outbox_dispatcher().dispatch_email_batch()
        world.clock.advance(hours=1)
    assert all(m.status == "failed" and m.last_error == "still down" for m in rows(world))
    assert (await world.outbox_dispatcher().dispatch_email_batch()).claimed == 0


async def test_permanent_errors_fail_at_once(world: World) -> None:
    await queue_quote(world)
    world.email.fail_with = EmailSendError("address rejected", permanent=True)
    result = await world.outbox_dispatcher().dispatch_email_batch()
    assert len(result.failed) == 2
    assert all(m.status == "failed" and m.attempts == 1 for m in rows(world))


async def test_unaddressed_rows_are_never_sent(world: World) -> None:
    """The quote stored these as failed; the worker does not pick them up."""
    world.business_inbox = []
    await queue_quote(world)
    result = await world.outbox_dispatcher().dispatch_email_batch()
    assert result.claimed == 0
    assert world.email.sent == []
    assert all(m.status == "failed" for m in rows(world))


async def test_crashed_worker_rows_are_reclaimed_after_the_lease(world: World) -> None:
    await queue_quote(world)
    dispatcher = world.outbox_dispatcher()
    claimed = await dispatcher.outbox.claim(
        channel="email",
        now=world.clock(),
        lease_until=world.clock() + world.outbox_policy.lease,
        max_attempts=world.outbox_policy.max_attempts,
        limit=10,
    )
    assert len(claimed) == 2  # ...and the worker dies here, before sending

    assert (await world.outbox_dispatcher().dispatch_email_batch()).claimed == 0  # leased
    world.clock.advance(minutes=6)
    result = await world.outbox_dispatcher().dispatch_email_batch()
    assert result.sent == 2
    assert all(m.status == "sent" and m.attempts == 2 for m in rows(world))


async def test_rows_that_keep_crashing_the_worker_end_up_failed(world: World) -> None:
    await queue_quote(world)
    for m in rows(world):
        m.status, m.attempts = "sending", world.outbox_policy.max_attempts
        m.locked_until = world.clock()
    world.clock.advance(seconds=1)
    assert (await world.outbox_dispatcher().dispatch_email_batch()).claimed == 0
    assert all(m.status == "failed" for m in rows(world))


async def test_a_lost_lease_does_not_overwrite_the_new_owner(world: World) -> None:
    await queue_quote(world)
    [message, _] = rows(world)
    repo = world.outbox_dispatcher().outbox
    first = world.clock() + world.outbox_policy.lease
    await repo.claim(
        channel="email", now=world.clock(), lease_until=first, max_attempts=3, limit=10
    )
    world.clock.advance(minutes=6)
    second = world.clock() + world.outbox_policy.lease
    await repo.claim(
        channel="email", now=world.clock(), lease_until=second, max_attempts=3, limit=10
    )
    assert await repo.finish(message.id, first, status="sent") is False
    assert message.status == "sending" and message.locked_until == second
