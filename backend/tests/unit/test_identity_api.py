"""HTTP-level tests: routes, guards and error shapes, with services backed by in-memory fakes."""

from collections.abc import AsyncIterator

import httpx
import pytest

from app.api import deps
from app.main import create_app
from tests.br1 import assert_no_stock_leak
from tests.conftest import make_settings, start_client
from tests.fakes import World

PASSWORD = "correct horse battery"
ADMIN_PASSWORD = "admin password 1"


@pytest.fixture
def world() -> World:
    return World()


@pytest.fixture
async def client(world: World) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(make_settings())
    app.dependency_overrides[deps.get_auth_service] = world.auth_service
    app.dependency_overrides[deps.get_customer_service] = world.customer_service
    app.dependency_overrides[deps.get_customer_admin_service] = world.customer_admin_service
    app.dependency_overrides[deps.get_app_config_service] = world.app_config_service
    async for c in start_client(app):
        yield c


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def admin_token(client: httpx.AsyncClient, world: World, role: str = "admin") -> str:
    email = f"{role}@example.com"
    await world.admin(email=email, role=role)
    response = await client.post(
        "/api/v1/admin/auth/login", json={"email": email, "password": ADMIN_PASSWORD}
    )
    assert response.status_code == 200, response.text
    return str(response.json()["access_token"])


async def customer_token(client: httpx.AsyncClient, world: World) -> str:
    await world.active_customer()
    response = await client.post(
        "/api/v1/customer/auth/login", json={"email": "acme@example.com", "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    return str(response.json()["access_token"])


async def test_onboarding_journey(client: httpx.AsyncClient, world: World) -> None:
    """Admin creates a customer -> customer sets a password with the code -> logs in."""
    token = await admin_token(client, world)
    created = await client.post(
        "/api/v1/admin/customers",
        headers=bearer(token),
        json={"email": "acme@example.com", "company_name": "Acme Traders", "notes": "internal"},
    )
    assert created.status_code == 201
    body = created.json()
    assert body["customer"]["setup_pending"] is True
    assert body["customer"]["has_password"] is False
    code = body["setup"]["setup_code"]

    activated = await client.post(
        "/api/v1/customer/auth/set-password",
        json={"email": "acme@example.com", "setup_code": code, "new_password": PASSWORD},
    )
    assert activated.status_code == 200
    me = await client.get("/api/v1/customer/me", headers=bearer(activated.json()["access_token"]))
    assert me.status_code == 200
    assert me.json()["company_name"] == "Acme Traders"
    assert "notes" not in me.json()  # admin-only field never reaches the customer
    assert_no_stock_leak(me.json())

    login = await client.post(
        "/api/v1/customer/auth/login", json={"email": "acme@example.com", "password": PASSWORD}
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"


async def test_missing_token_is_401_with_challenge(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/customer/me")
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.json()["code"] == "unauthenticated"


async def test_tokens_only_work_for_their_own_audience(
    client: httpx.AsyncClient, world: World
) -> None:
    customer = await customer_token(client, world)
    admin = await admin_token(client, world)
    assert (
        await client.get("/api/v1/admin/customers", headers=bearer(customer))
    ).status_code == 401
    assert (await client.get("/api/v1/customer/me", headers=bearer(admin))).status_code == 401


async def test_staff_can_read_but_not_change_customers(
    client: httpx.AsyncClient, world: World
) -> None:
    token = await admin_token(client, world, role="staff")
    assert (await client.get("/api/v1/admin/customers", headers=bearer(token))).status_code == 200
    response = await client.post(
        "/api/v1/admin/customers",
        headers=bearer(token),
        json={"email": "acme@example.com", "company_name": "Acme"},
    )
    assert response.status_code == 403
    assert response.json()["code"] == "admin_role_required"


async def test_deactivated_customer_is_refused_on_the_next_request(
    client: httpx.AsyncClient, world: World
) -> None:
    """Acceptance criterion §13 #4 (app half)."""
    token = await customer_token(client, world)
    admin = await admin_token(client, world)
    customer_id = next(iter(world.customers.rows))
    assert (await client.get("/api/v1/customer/me", headers=bearer(token))).status_code == 200

    response = await client.post(
        f"/api/v1/admin/customers/{customer_id}/deactivate", headers=bearer(admin)
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is False
    assert (await client.get("/api/v1/customer/me", headers=bearer(token))).status_code == 401


async def test_login_errors_are_generic_and_lockout_is_429(
    client: httpx.AsyncClient, world: World
) -> None:
    await world.active_customer()
    for _ in range(world.policy.max_failures_per_user):
        response = await client.post(
            "/api/v1/customer/auth/login", json={"email": "acme@example.com", "password": "nope"}
        )
        assert response.status_code == 401
        assert response.json() == {
            "code": "invalid_credentials",
            "message": "Invalid email or password.",
        }
    locked = await client.post(
        "/api/v1/customer/auth/login", json={"email": "acme@example.com", "password": PASSWORD}
    )
    assert locked.status_code == 429
    assert locked.json()["code"] == "too_many_attempts"


async def test_refresh_and_logout(client: httpx.AsyncClient, world: World) -> None:
    await world.active_customer()
    login = (
        await client.post(
            "/api/v1/customer/auth/login", json={"email": "acme@example.com", "password": PASSWORD}
        )
    ).json()
    refreshed = await client.post(
        "/api/v1/customer/auth/refresh", json={"refresh_token": login["refresh_token"]}
    )
    assert refreshed.status_code == 200
    access = refreshed.json()["access_token"]

    assert (
        await client.post("/api/v1/customer/auth/logout", headers=bearer(access))
    ).status_code == 204
    assert (await client.get("/api/v1/customer/me", headers=bearer(access))).status_code == 401


async def test_app_config_is_public_and_admin_settable(
    client: httpx.AsyncClient, world: World
) -> None:
    assert (await client.get("/api/v1/customer/app-config")).json() == {"min_mobile_version": None}
    token = await admin_token(client, world)
    bad = await client.put(
        "/api/v1/admin/app-config", headers=bearer(token), json={"min_mobile_version": "one"}
    )
    assert bad.status_code == 422
    ok = await client.put(
        "/api/v1/admin/app-config", headers=bearer(token), json={"min_mobile_version": "1.4.0"}
    )
    assert ok.status_code == 200
    assert (await client.get("/api/v1/customer/app-config")).json() == {
        "min_mobile_version": "1.4.0"
    }


async def test_admin_customer_management_endpoints(client: httpx.AsyncClient, world: World) -> None:
    token = await admin_token(client, world)
    created = (
        await client.post(
            "/api/v1/admin/customers",
            headers=bearer(token),
            json={"email": "acme@example.com", "company_name": "Acme"},
        )
    ).json()
    cid = created["customer"]["id"]

    listing = await client.get("/api/v1/admin/customers?q=acm", headers=bearer(token))
    assert listing.json()["total"] == 1

    patched = await client.patch(
        f"/api/v1/admin/customers/{cid}", headers=bearer(token), json={"contact_name": "Ali"}
    )
    assert patched.json()["contact_name"] == "Ali"

    phone = await client.post(
        f"/api/v1/admin/customers/{cid}/phones",
        headers=bearer(token),
        json={"phone": "+92 300 1234567"},
    )
    assert phone.status_code == 201
    assert phone.json()["phone_e164"] == "+923001234567"

    dup = await client.post(
        "/api/v1/admin/customers",
        headers=bearer(token),
        json={"email": "ACME@example.com", "company_name": "Other"},
    )
    assert dup.status_code == 409
    assert dup.json()["code"] == "email_taken"

    reset = await client.post(
        f"/api/v1/admin/customers/{cid}/reset-credential", headers=bearer(token)
    )
    assert set(reset.json()) == {"setup_code", "expires_at"}

    missing = await client.get(
        "/api/v1/admin/customers/00000000-0000-0000-0000-000000000000", headers=bearer(token)
    )
    assert missing.status_code == 404
