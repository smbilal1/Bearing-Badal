"""Immediate email sending from the API (app/email_dispatch.py): new outbox emails go out right
after the request, the worker's poll stays the safety net, and nothing is sent twice."""

import asyncio
from collections.abc import AsyncIterator

import httpx
import pytest

from app.api import deps
from app.email_dispatch import EmailKicker
from app.integrations.email.base import EmailSendError
from app.main import build_email_kicker, create_app
from tests.conftest import make_settings, start_client
from tests.fakes import World

PASSWORD = "correct horse battery"
API = "/api/v1/customer"


class Calls:
    """A dispatch function that records passes and returns scripted claim counts."""

    def __init__(self, *claimed: int, gate: asyncio.Event | None = None) -> None:
        self.claimed = list(claimed)
        self.passes = 0
        self.gate = gate

    async def __call__(self) -> int:
        self.passes += 1
        if self.gate is not None:
            await self.gate.wait()
        return self.claimed.pop(0) if self.claimed else 0


async def settle(kicker: EmailKicker) -> None:
    await kicker.aclose(timeout_seconds=5)


# --- EmailKicker ---------------------------------------------------------------------------


async def test_kick_sends_once_in_the_background() -> None:
    calls = Calls(1)
    kicker = EmailKicker(calls, batch_size=20)
    kicker.kick()
    assert calls.passes == 0  # kick() only schedules; the request is not held up
    await settle(kicker)
    assert calls.passes == 1


async def test_disabled_kicker_does_nothing() -> None:
    kicker = EmailKicker(None, batch_size=20)
    kicker.kick()
    await settle(kicker)
    assert kicker.enabled is False


async def test_kicks_during_a_pass_fold_into_one_more_pass() -> None:
    gate = asyncio.Event()
    calls = Calls(1, 1, gate=gate)
    kicker = EmailKicker(calls, batch_size=20)
    kicker.kick()
    await asyncio.sleep(0)  # the first pass is now running
    for _ in range(5):
        kicker.kick()  # e.g. five more quotes saved meanwhile
    gate.set()
    await settle(kicker)
    assert calls.passes == 2


async def test_a_full_batch_keeps_going_until_the_queue_is_empty() -> None:
    calls = Calls(20, 20, 3)
    kicker = EmailKicker(calls, batch_size=20)
    kicker.kick()
    await settle(kicker)
    assert calls.passes == 3


async def test_an_error_is_swallowed_and_the_next_kick_works() -> None:
    async def broken() -> int:
        raise RuntimeError("database down")

    kicker = EmailKicker(broken, batch_size=20)
    kicker.kick()
    await settle(kicker)  # no exception escapes

    calls = Calls(1)
    kicker._dispatch = calls
    kicker.kick()
    await settle(kicker)
    assert calls.passes == 1


async def test_shutdown_cancels_a_send_that_takes_too_long() -> None:
    calls = Calls(1, gate=asyncio.Event())  # never released
    kicker = EmailKicker(calls, batch_size=20)
    kicker.kick()
    await asyncio.sleep(0)
    await kicker.aclose(timeout_seconds=0.05)  # returns instead of hanging


def test_build_email_kicker_follows_the_setting() -> None:
    off = build_email_kicker(make_settings(email_send_immediately=False), None)  # type: ignore[arg-type]
    on = build_email_kicker(make_settings(email_send_immediately=True), None)  # type: ignore[arg-type]
    assert (off.enabled, on.enabled) == (False, True)


def test_api_refuses_the_fake_email_provider_in_prod() -> None:
    settings = make_settings(env="prod", email_send_immediately=True, email_provider="fake")
    with pytest.raises(RuntimeError, match="not allowed in prod"):
        build_email_kicker(settings, None)  # type: ignore[arg-type]


async def test_app_starts_with_immediate_sending_on() -> None:
    app = create_app(make_settings(email_send_immediately=True))
    async for client in start_client(app):
        assert (await client.get("/healthz")).status_code == 200
        assert app.state.email_kicker.enabled is True


# --- Over HTTP: the email is sent before the worker's next poll -------------------------------


@pytest.fixture
def world() -> World:
    return World()


@pytest.fixture
def kicker(world: World) -> EmailKicker:
    async def dispatch() -> int:
        return (await world.outbox_dispatcher().dispatch_email_batch()).claimed

    return EmailKicker(dispatch, batch_size=20)


@pytest.fixture
async def client(world: World, kicker: EmailKicker) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(make_settings())
    app.dependency_overrides[deps.get_auth_service] = world.auth_service
    app.dependency_overrides[deps.get_signup_service] = world.signup_service
    app.dependency_overrides[deps.get_catalog_service] = world.catalog_service
    app.dependency_overrides[deps.get_availability_service] = world.availability_service
    app.dependency_overrides[deps.get_quote_service] = world.quote_service
    app.dependency_overrides[deps.get_email_kicker] = lambda: kicker
    async for c in start_client(app):
        yield c


async def login(client: httpx.AsyncClient, world: World) -> dict[str, str]:
    await world.active_customer(email="acme@example.com")
    response = await client.post(
        f"{API}/auth/login", json={"email": "acme@example.com", "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def create_quote(
    client: httpx.AsyncClient, auth: dict[str, str], world: World, key: str
) -> httpx.Response:
    option = await world.option()
    body = {"option_id": str(option.option.id), "quantity": 2, "reply_via": "email"}
    return await client.post(f"{API}/quotes", headers={**auth, "Idempotency-Key": key}, json=body)


async def test_quote_alert_is_sent_right_after_the_request(
    client: httpx.AsyncClient, world: World, kicker: EmailKicker
) -> None:
    auth = await login(client, world)
    created = await create_quote(client, auth, world, "k1")
    assert created.status_code == 201, created.text
    await settle(kicker)

    assert [tuple(m.to) for m in world.email.sent] == [("sales@example.com",)]
    assert [m.status for m in world.quotes.outbox.values()] == ["sent"]
    # The worker's next poll finds nothing left: the email is not sent twice.
    assert (await world.outbox_dispatcher().dispatch_email_batch()).claimed == 0


async def test_a_retried_quote_request_sends_nothing_new(
    client: httpx.AsyncClient, world: World, kicker: EmailKicker
) -> None:
    auth = await login(client, world)
    option = await world.option()
    body = {"option_id": str(option.option.id), "quantity": 2, "reply_via": "email"}
    headers = {**auth, "Idempotency-Key": "same"}
    assert (await client.post(f"{API}/quotes", headers=headers, json=body)).status_code == 201
    assert (await client.post(f"{API}/quotes", headers=headers, json=body)).status_code == 200
    await settle(kicker)
    assert len(world.email.sent) == 1


async def test_a_failed_immediate_send_is_left_for_the_worker(
    client: httpx.AsyncClient, world: World, kicker: EmailKicker
) -> None:
    auth = await login(client, world)
    world.email.fail_with = EmailSendError("SMTP down")
    assert (await create_quote(client, auth, world, "k1")).status_code == 201
    await settle(kicker)
    (row,) = world.quotes.outbox.values()
    assert (row.status, row.attempts) == ("pending", 1)  # retried later by the worker

    world.email.fail_with = None
    world.clock.advance(minutes=10)  # the worker's next poll
    assert (await world.outbox_dispatcher().dispatch_email_batch()).sent == 1
    assert row.status == "sent"


async def test_signup_code_is_sent_right_after_the_request(
    client: httpx.AsyncClient, world: World, kicker: EmailKicker
) -> None:
    body = {"email": "new@company.com", "phone": "+92 300 1234567", "password": PASSWORD}
    assert (await client.post(f"{API}/auth/signup", json=body)).status_code == 202
    await settle(kicker)
    assert [tuple(m.to) for m in world.email.sent] == [("new@company.com",)]

    world.clock.advance(minutes=2)  # past the resend cooldown
    resend = await client.post(f"{API}/auth/resend-code", json={"email": "new@company.com"})
    assert resend.status_code == 202
    await settle(kicker)
    assert len(world.email.sent) == 2
