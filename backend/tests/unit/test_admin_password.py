"""Admin "forgot password" (emailed one-time link) and "change password" (needs the current
password), at the service level and over HTTP."""

from collections.abc import AsyncIterator
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.api import deps
from app.core.exceptions import InvalidInputError, RateLimitedError, UnauthenticatedError
from app.main import create_app
from app.modules.notifications.emails import admin_password_reset_email
from tests.conftest import make_settings, start_client
from tests.fakes import World

EMAIL = "owner@example.com"
OLD = "admin password 1"
NEW = "brand new password 2"
IP = "10.0.0.1"


@pytest.fixture
def world() -> World:
    return World()


def token_of(link: str) -> str:
    return parse_qs(urlparse(link).query)["token"][0]


async def request_link(world: World, email: str = EMAIL, ip: str = IP) -> str:
    await world.admin_password_reset_service().request_reset(email=email, client_ip=ip)
    return world.last_admin_reset_link(email)


# --- Forgot password -------------------------------------------------------------------------


async def test_a_reset_link_is_emailed_to_the_admin(world: World) -> None:
    await world.admin(email=EMAIL)
    link = await request_link(world)

    assert link.startswith("https://admin.example.com/reset-password?token=")
    (message,) = world.quotes.outbox.values()
    assert (message.kind, message.payload["to"], message.quote_id) == (
        "admin_password_reset",
        [EMAIL],
        None,
    )
    assert message.payload["subject"] == "Reset your Bearing Badal admin password"
    # Only the hash is stored: the database alone cannot rebuild the link.
    (reset,) = world.admin_resets.rows.values()
    assert reset.token_hash == world.tokens.hash(token_of(link))
    assert token_of(link) not in reset.token_hash
    assert reset.expires_at == world.clock() + timedelta(minutes=30)


async def test_unknown_or_disabled_admins_get_nothing_and_no_error(world: World) -> None:
    disabled = await world.admin(email="gone@example.com")
    disabled.is_active = False
    service = world.admin_password_reset_service()
    await service.request_reset(email="nobody@example.com", client_ip=IP)
    await service.request_reset(email="gone@example.com", client_ip=IP)
    await service.request_reset(email="   ", client_ip=IP)
    assert world.quotes.outbox == {} and world.admin_resets.rows == {}


async def test_reset_sets_the_password_once_and_signs_out_everywhere(world: World) -> None:
    await world.admin(email=EMAIL, password=OLD)
    auth = world.auth_service()
    session = await auth.login_admin(EMAIL, OLD, client_ip=IP)
    link = await request_link(world)

    await world.admin_password_reset_service().reset_password(
        token=token_of(link), new_password=NEW
    )

    assert await auth.login_admin(EMAIL, NEW, client_ip=IP)
    with pytest.raises(UnauthenticatedError):
        await auth.login_admin(EMAIL, OLD, client_ip=IP)
    with pytest.raises(UnauthenticatedError):  # the old session no longer works
        await auth.authenticate_admin(session.access_token)
    with pytest.raises(InvalidInputError, match="invalid or has expired"):  # one-time
        await world.admin_password_reset_service().reset_password(
            token=token_of(link), new_password="another password 3"
        )


async def test_an_expired_or_unknown_link_is_refused(world: World) -> None:
    await world.admin(email=EMAIL)
    link = await request_link(world)
    world.clock.advance(minutes=31)
    service = world.admin_password_reset_service()
    for token in (token_of(link), "x" * 43):
        with pytest.raises(InvalidInputError) as caught:
            await service.reset_password(token=token, new_password=NEW)
        assert caught.value.code == "invalid_reset_link"


async def test_a_new_link_closes_the_older_one(world: World) -> None:
    await world.admin(email=EMAIL)
    first = await request_link(world)
    world.clock.advance(seconds=5)
    second = await request_link(world)
    service = world.admin_password_reset_service()
    with pytest.raises(InvalidInputError):
        await service.reset_password(token=token_of(first), new_password=NEW)
    await service.reset_password(token=token_of(second), new_password=NEW)


async def test_a_weak_password_keeps_the_link_usable(world: World) -> None:
    await world.admin(email=EMAIL)
    link = await request_link(world)
    service = world.admin_password_reset_service()
    with pytest.raises(InvalidInputError) as caught:
        await service.reset_password(token=token_of(link), new_password="short")
    assert caught.value.code == "weak_password"
    await service.reset_password(token=token_of(link), new_password=NEW)


async def test_reset_lifts_the_login_lockout(world: World) -> None:
    await world.admin(email=EMAIL, password=OLD)
    auth = world.auth_service()
    for _ in range(world.policy.max_failures_per_user):
        with pytest.raises(UnauthenticatedError):
            await auth.login_admin(EMAIL, "wrong password!", client_ip=IP)
    with pytest.raises(RateLimitedError):
        await auth.login_admin(EMAIL, OLD, client_ip=IP)

    link = await request_link(world)
    await world.admin_password_reset_service().reset_password(
        token=token_of(link), new_password=NEW
    )
    assert await auth.login_admin(EMAIL, NEW, client_ip=IP)


async def test_hourly_limits(world: World) -> None:
    await world.admin(email=EMAIL)
    service = world.admin_password_reset_service()
    for _ in range(3):
        await service.request_reset(email=EMAIL, client_ip=IP)
    await service.request_reset(email=EMAIL, client_ip=IP)  # 4th: silently nothing
    assert len(world.quotes.outbox) == 3

    for _ in range(6):
        await service.request_reset(email="nobody@example.com", client_ip=IP)
    with pytest.raises(RateLimitedError):  # 11th from this IP
        await service.request_reset(email=EMAIL, client_ip=IP)
    await service.request_reset(email="nobody@example.com", client_ip="10.0.0.2")

    world.clock.advance(hours=1, seconds=1)
    await service.request_reset(email=EMAIL, client_ip=IP)
    assert len(world.quotes.outbox) == 4


def test_the_email_has_a_button_and_escapes_the_link() -> None:
    link = "https://admin.example.com/reset-password?token=abc&x=<y>"
    payload = admin_password_reset_email(to=EMAIL, name="Owner", link=link, valid_minutes=30)
    assert (
        "href='https://admin.example.com/reset-password?token=abc&amp;x=&lt;y&gt;'"
        in (payload["body_html"])
    )
    assert ">Reset password</a>" in payload["body_html"]
    assert link in payload["body_text"] and "30 minutes" in payload["body_text"]


# --- Change password -------------------------------------------------------------------------


async def test_change_password_needs_the_current_one(world: World) -> None:
    await world.admin(email=EMAIL, password=OLD)
    auth = world.auth_service()
    here = await auth.login_admin(EMAIL, OLD, client_ip=IP)
    elsewhere = await auth.login_admin(EMAIL, OLD, client_ip="10.0.0.9")
    principal = await auth.authenticate_admin(here.access_token)

    with pytest.raises(InvalidInputError) as caught:
        await auth.change_admin_password(
            principal, current_password="not it at all", new_password=NEW, client_ip=IP
        )
    assert caught.value.code == "wrong_password"
    with pytest.raises(InvalidInputError) as caught:
        await auth.change_admin_password(
            principal, current_password=OLD, new_password=OLD, client_ip=IP
        )
    assert caught.value.code == "same_password"

    await auth.change_admin_password(
        principal, current_password=OLD, new_password=NEW, client_ip=IP
    )

    assert await auth.authenticate_admin(here.access_token)  # this device stays signed in
    with pytest.raises(UnauthenticatedError):  # other devices are signed out
        await auth.authenticate_admin(elsewhere.access_token)
    assert await auth.login_admin(EMAIL, NEW, client_ip=IP)


async def test_wrong_current_passwords_count_toward_the_lockout(world: World) -> None:
    await world.admin(email=EMAIL, password=OLD)
    auth = world.auth_service()
    principal = await auth.authenticate_admin(
        (await auth.login_admin(EMAIL, OLD, client_ip=IP)).access_token
    )
    for _ in range(world.policy.max_failures_per_user):
        with pytest.raises(InvalidInputError):
            await auth.change_admin_password(
                principal, current_password="guess guess!", new_password=NEW, client_ip=IP
            )
    with pytest.raises(RateLimitedError):  # even the right password is refused now
        await auth.change_admin_password(
            principal, current_password=OLD, new_password=NEW, client_ip=IP
        )


# --- Over HTTP -----------------------------------------------------------------------------


@pytest.fixture
async def client(world: World) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(make_settings())
    app.dependency_overrides[deps.get_auth_service] = world.auth_service
    app.dependency_overrides[deps.get_admin_password_reset_service] = (
        world.admin_password_reset_service
    )
    async for c in start_client(app):
        yield c


API = "/api/v1/admin/auth"


async def test_forgot_and_reset_over_http(client: httpx.AsyncClient, world: World) -> None:
    await world.admin(email=EMAIL, password=OLD)

    known = await client.post(f"{API}/forgot-password", json={"email": EMAIL})
    unknown = await client.post(f"{API}/forgot-password", json={"email": "who@example.com"})
    assert (known.status_code, unknown.status_code) == (202, 202)
    assert known.json() == unknown.json()  # reveals nothing

    token = token_of(world.last_admin_reset_link(EMAIL))
    weak = await client.post(f"{API}/reset-password", json={"token": token, "new_password": "x"})
    assert weak.status_code == 422
    done = await client.post(f"{API}/reset-password", json={"token": token, "new_password": NEW})
    assert done.status_code == 204
    again = await client.post(f"{API}/reset-password", json={"token": token, "new_password": NEW})
    assert (again.status_code, again.json()["code"]) == (422, "invalid_reset_link")

    login = await client.post(f"{API}/login", json={"email": EMAIL, "password": NEW})
    assert login.status_code == 200


async def test_change_password_over_http(client: httpx.AsyncClient, world: World) -> None:
    await world.admin(email=EMAIL, password=OLD)
    body = {"current_password": OLD, "new_password": NEW}
    assert (await client.post(f"{API}/change-password", json=body)).status_code == 401

    login = await client.post(f"{API}/login", json={"email": EMAIL, "password": OLD})
    auth = {"Authorization": f"Bearer {login.json()['access_token']}"}
    wrong = await client.post(
        f"{API}/change-password",
        headers=auth,
        json={"current_password": "nope nope nope", "new_password": NEW},
    )
    assert (wrong.status_code, wrong.json()["code"]) == (422, "wrong_password")
    assert (await client.post(f"{API}/change-password", headers=auth, json=body)).status_code == 204
    assert (await client.get("/api/v1/admin/me", headers=auth)).status_code == 200


def test_prod_needs_an_https_portal_url() -> None:
    with pytest.raises(ValueError, match="https"):
        make_settings(env="prod", admin_portal_url="http://admin.example.com")
    with pytest.raises(ValueError, match="origin"):
        make_settings(admin_portal_url="https://admin.example.com/path")
    assert make_settings(admin_portal_url="https://a.example.com/").admin_portal_url == (
        "https://a.example.com"
    )
