"""Customer API (B4) and admin quote routes over HTTP, with services backed by fakes.

Covers acceptance §13 #1, #2, #3 and #5 at the HTTP level. Every customer response passes
through the BR-1 sentinel check.
"""

import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest

from app.api import deps
from app.main import create_app
from app.modules.catalog.admin_repository import OptionAdminRow
from tests.br1 import STOCK_SENTINEL, assert_no_stock_leak
from tests.conftest import make_settings, start_client
from tests.fakes import World

PASSWORD = "correct horse battery"
ADMIN_PASSWORD = "admin password 1"
API = "/api/v1/customer"


@pytest.fixture
def world() -> World:
    return World()


@pytest.fixture
async def client(world: World) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(make_settings())
    app.dependency_overrides[deps.get_auth_service] = world.auth_service
    app.dependency_overrides[deps.get_catalog_service] = world.catalog_service
    app.dependency_overrides[deps.get_availability_service] = world.availability_service
    app.dependency_overrides[deps.get_quote_service] = world.quote_service
    app.dependency_overrides[deps.get_quote_admin_service] = world.quote_admin_service
    async for c in start_client(app):
        yield c


async def login(
    client: httpx.AsyncClient, world: World, email: str = "acme@example.com"
) -> dict[str, str]:
    await world.active_customer(email=email)
    response = await client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def admin_login(client: httpx.AsyncClient, world: World, role: str) -> dict[str, str]:
    email = f"{role}@example.com"
    await world.admin(email=email, role=role)
    response = await client.post(
        "/api/v1/admin/auth/login", json={"email": email, "password": ADMIN_PASSWORD}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def quote(
    client: httpx.AsyncClient,
    auth: dict[str, str],
    option: OptionAdminRow,
    qty: int = 10,
    key: str = "key-1",
    **extra: object,
) -> httpx.Response:
    body = {"option_id": str(option.option.id), "quantity": qty, "reply_via": "email", **extra}
    return await client.post(f"{API}/quotes", headers={**auth, "Idempotency-Key": key}, json=body)


async def test_customer_endpoints_require_a_customer_token(
    client: httpx.AsyncClient, world: World
) -> None:
    admin = await admin_login(client, world, "admin")
    some_id = uuid.uuid4()
    requests = [
        ("GET", f"{API}/brands"),
        ("GET", f"{API}/bearings"),
        ("GET", f"{API}/bearings/{some_id}"),
        ("POST", f"{API}/availability"),
        ("POST", f"{API}/quotes"),
        ("GET", f"{API}/quotes"),
        ("GET", f"{API}/quotes/{some_id}"),
    ]
    for method, path in requests:
        assert (await client.request(method, path)).status_code == 401
        # Admin tokens are not customer tokens (FR-AUTH-7).
        assert (await client.request(method, path, headers=admin)).status_code == 401


async def test_search_returns_one_card_per_brand_and_never_shows_stock(
    client: httpx.AsyncClient, world: World
) -> None:
    """Acceptance §13 #1, as changed 2026-10-27: one result per bearing and brand, carrying
    the option_id to check and quote; no supplier, no stock."""
    auth = await login(client, world)
    skf = await world.option(stock=STOCK_SENTINEL, city="Lahore")
    fag = await world.option(stock=STOCK_SENTINEL, brand="FAG", city="Karachi")
    hidden = await world.option(stock=STOCK_SENTINEL, brand="NSK")
    await world.catalog_admin_service().update_option(hidden.option.id, {"is_active": False})
    await world.option(number="7000", stock=1)

    response = await client.get(f"{API}/bearings", headers=auth, params={"q": "6205 2rs"})
    assert response.status_code == 200, response.text
    assert_no_stock_leak(response.content)
    body = response.json()
    assert body["total"] == 2
    assert [(i["bearing_number"], i["brand"]["name"]) for i in body["items"]] == [
        ("6205-2RS", "FAG"),
        ("6205-2RS", "SKF"),
    ]
    card = body["items"][1]
    assert set(card) == {
        "option_id",
        "bearing_id",
        "bearing_number",
        "description",
        "brand",
        "type",
        "city",
    }
    assert (card["option_id"], card["city"], card["type"]) == (str(skf.option.id), "Lahore", "2RS")
    assert "supplier" not in response.text.lower() and "Karachi Bearing House" not in response.text
    assert body["filters"] == {
        "brands": [
            {"id": str(fag.option.brand_id), "name": "FAG"},
            {"id": str(skf.option.brand_id), "name": "SKF"},
        ],
        "cities": ["Karachi", "Lahore"],
    }

    # The card's option_id is what availability and quotes take.
    check = await client.post(
        f"{API}/availability", headers=auth, json={"option_id": card["option_id"], "quantity": 1}
    )
    assert check.json() == {"available": True}

    detail = await client.get(f"{API}/bearings/{skf.option.bearing_id}", headers=auth)
    assert detail.status_code == 200
    assert_no_stock_leak(detail.content)
    assert [set(o) for o in detail.json()["options"]] == [{"id", "type", "city", "brand"}] * 2

    assert (
        await client.get(f"{API}/bearings", headers=auth, params={"limit": 51})
    ).status_code == 422


async def test_brand_and_city_filters(client: httpx.AsyncClient, world: World) -> None:
    """Each filter's choices ignore that filter, so the other choices stay visible."""
    auth = await login(client, world)
    skf = await world.option(city="Lahore")
    fag = await world.option(brand="FAG", city="Karachi")
    await world.option(brand="FAG", number="6301", city="Lahore")
    await world.option(brand="NSK", number="6302")  # no city

    by_brand = (
        await client.get(
            f"{API}/bearings",
            headers=auth,
            params={"q": "6205", "brand_id": str(fag.option.brand_id)},
        )
    ).json()
    assert [i["option_id"] for i in by_brand["items"]] == [str(fag.option.id)]
    assert [b["name"] for b in by_brand["filters"]["brands"]] == ["FAG", "SKF"]
    assert by_brand["filters"]["cities"] == ["Karachi"]

    by_city = (
        await client.get(f"{API}/bearings", headers=auth, params={"city": "lahore"})
    ).json()  # any case
    assert sorted(i["bearing_number"] for i in by_city["items"]) == ["6205-2RS", "6301"]
    assert [b["name"] for b in by_city["filters"]["brands"]] == ["FAG", "SKF"]
    assert by_city["filters"]["cities"] == ["Karachi", "Lahore"]  # NSK has no city

    everything = (await client.get(f"{API}/bearings", headers=auth)).json()
    assert everything["total"] == 4  # options without a city show when no city is chosen
    assert str(skf.option.id) in {i["option_id"] for i in everything["items"]}


async def test_search_by_brand_name_shows_only_that_brand(
    client: httpx.AsyncClient, world: World
) -> None:
    auth = await login(client, world)
    await world.option()
    await world.option(brand="FAG")
    found = (await client.get(f"{API}/bearings", headers=auth, params={"q": "skf"})).json()
    assert [i["brand"]["name"] for i in found["items"]] == ["SKF"]
    assert [b["name"] for b in found["filters"]["brands"]] == ["SKF"]


async def test_suppliers_cannot_be_searched_by_customers(
    client: httpx.AsyncClient, world: World
) -> None:
    auth = await login(client, world)
    await world.option(supplier="Karachi Bearing House")
    found = (await client.get(f"{API}/bearings", headers=auth, params={"q": "karachi"})).json()
    assert found["total"] == 0 and found["filters"] == {"brands": [], "cities": []}


async def test_brand_filter_list(client: httpx.AsyncClient, world: World) -> None:
    """The company filter: active brands with something to offer, by name."""
    auth = await login(client, world)
    await world.option(brand="SKF")
    await world.option(brand="FAG", number="7000")
    hidden = await world.option(brand="NSK", number="6301")
    await world.catalog_admin_service().update_option(hidden.option.id, {"is_active": False})
    await world.catalog_admin_service().create_brand("Timken")  # no bearings yet

    response = await client.get(f"{API}/brands", headers=auth)
    assert response.status_code == 200, response.text
    assert [b["name"] for b in response.json()] == ["FAG", "SKF"]
    assert set(response.json()[0]) == {"id", "name"}


async def test_inactive_bearing_is_not_found(client: httpx.AsyncClient, world: World) -> None:
    auth = await login(client, world)
    option = await world.option()
    await world.catalog_admin_service().update_bearing(
        option.option.bearing_id, {"is_active": False}
    )
    response = await client.get(f"{API}/bearings/{option.option.bearing_id}", headers=auth)
    assert response.status_code == 404
    assert response.json()["code"] == "bearing_not_found"


async def test_availability_is_yes_or_no_in_the_same_shape(
    client: httpx.AsyncClient, world: World
) -> None:
    """Acceptance §13 #2: 80 in stock -> 50 available, 100 not; identical shapes."""
    auth = await login(client, world)
    option = await world.option(stock=80)

    async def ask(qty: Any) -> httpx.Response:
        return await client.post(
            f"{API}/availability",
            headers=auth,
            json={"option_id": str(option.option.id), "quantity": qty},
        )

    yes, no = await ask(50), await ask(100)
    assert (yes.status_code, yes.json()) == (200, {"available": True})
    assert (no.status_code, no.json()) == (200, {"available": False})
    assert yes.headers.keys() == no.headers.keys()
    assert_no_stock_leak(yes.content, no.content)

    for bad in ["50", 50.0, True, 0, -3, None]:
        response = await ask(bad)
        assert response.status_code == 422, bad
    too_big = await ask(100_001)
    assert (too_big.status_code, too_big.json()["code"]) == (422, "invalid_quantity")

    unknown = await client.post(
        f"{API}/availability", headers=auth, json={"option_id": str(uuid.uuid4()), "quantity": 1}
    )
    assert (unknown.status_code, unknown.json()["code"]) == (404, "option_not_found")


async def test_availability_limit_is_a_429_without_hints(
    client: httpx.AsyncClient, world: World
) -> None:
    auth = await login(client, world)
    option = await world.option(stock=STOCK_SENTINEL)
    payload = {"option_id": str(option.option.id), "quantity": 1}
    for _ in range(world.availability_policy.checks_per_option_per_day):
        assert (
            await client.post(f"{API}/availability", headers=auth, json=payload)
        ).status_code == 200
    limited = await client.post(f"{API}/availability", headers=auth, json=payload)
    assert limited.status_code == 429
    assert limited.json()["code"] == "availability_limit_reached"
    assert not any(h.lower().startswith(("x-ratelimit", "retry-after")) for h in limited.headers)
    assert_no_stock_leak(limited.content)


async def test_quote_create_retry_and_conflict(client: httpx.AsyncClient, world: World) -> None:
    """Acceptance §13 #3 (first half): one quote on double submit."""
    auth = await login(client, world)
    option = await world.option(stock=STOCK_SENTINEL)

    created = await quote(client, auth, option)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["reference"] == "QR-000001"
    assert body["status"] == "requested"
    assert body["is_backorder"] is False
    assert (body["reply_via"], body["reply_to"]) == ("email", "acme@example.com")
    assert (body["bearing_number"], body["brand"], body["type"], body["quantity"]) == (
        "6205-2RS",
        "SKF",
        "2RS",
        10,
    )
    assert "idempotency_key" not in body and "supplier_id" not in body
    assert_no_stock_leak(created.content)

    replay = await quote(client, auth, option)
    assert replay.status_code == 200
    assert replay.json() == body
    assert len(world.quotes.quotes) == 1 and len(world.quotes.outbox) == 1

    reused = await quote(client, auth, option, qty=11)
    assert (reused.status_code, reused.json()["code"]) == (409, "idempotency_key_reused")

    missing_key = await client.post(
        f"{API}/quotes",
        headers=auth,
        json={"option_id": str(option.option.id), "quantity": 1, "reply_via": "email"},
    )
    assert missing_key.status_code == 422
    missing_reply = await client.post(
        f"{API}/quotes",
        headers={**auth, "Idempotency-Key": "other"},
        json={"option_id": str(option.option.id), "quantity": 1},
    )
    assert missing_reply.status_code == 422
    bad_reply = await quote(client, auth, option, key="k3", reply_via="sms")
    assert bad_reply.status_code == 422


async def test_not_available_needs_consent_to_order(
    client: httpx.AsyncClient, world: World
) -> None:
    auth = await login(client, world)
    option = await world.option(stock=5)
    refused = await quote(client, auth, option, qty=6)
    assert (refused.status_code, refused.json()["code"]) == (409, "order_consent_required")
    assert_no_stock_leak(refused.content)

    # The same key can be used again: nothing was created.
    ordered = await quote(client, auth, option, qty=6, order_consent=True)
    assert ordered.status_code == 201, ordered.text
    assert ordered.json()["is_backorder"] is True


async def test_whatsapp_reply_needs_a_phone(client: httpx.AsyncClient, world: World) -> None:
    auth = await login(client, world)  # admin-created, no phone
    option = await world.option()
    response = await quote(client, auth, option, reply_via="whatsapp")
    assert (response.status_code, response.json()["code"]) == (422, "phone_required")


async def test_customers_see_only_their_own_quotes(client: httpx.AsyncClient, world: World) -> None:
    """Acceptance §13 #5: customer A cannot read customer B's quote (404)."""
    option = await world.option()
    a = await login(client, world, "acme@example.com")
    b = await login(client, world, "beta@example.com")
    a_quote = (await quote(client, a, option)).json()

    assert (await client.get(f"{API}/quotes/{a_quote['id']}", headers=a)).status_code == 200
    other = await client.get(f"{API}/quotes/{a_quote['id']}", headers=b)
    missing = await client.get(f"{API}/quotes/{uuid.uuid4()}", headers=b)
    assert other.status_code == missing.status_code == 404
    assert other.json() == missing.json()

    listing = await client.get(f"{API}/quotes", headers=b)
    assert listing.json() == {"items": [], "total": 0}
    mine = await client.get(f"{API}/quotes", headers=a, params={"status": "requested"})
    assert [q["id"] for q in mine.json()["items"]] == [a_quote["id"]]
    assert (await client.get(f"{API}/quotes", headers=a, params={"status": "x"})).status_code == 422


async def test_deactivated_customer_cannot_quote(client: httpx.AsyncClient, world: World) -> None:
    auth = await login(client, world)
    option = await world.option()
    customer = await world.customers.get_by_email("acme@example.com")
    assert customer is not None
    await world.customer_admin_service().deactivate(customer.id)
    assert (await quote(client, auth, option)).status_code == 401


async def test_admin_manages_quotes(client: httpx.AsyncClient, world: World) -> None:
    customer = await login(client, world)
    option = await world.option(stock=STOCK_SENTINEL)
    created = (await quote(client, customer, option)).json()
    admin_api = "/api/v1/admin/quotes"

    assert (await client.get(admin_api, headers=customer)).status_code == 401
    staff = await admin_login(client, world, "staff")

    assert (await client.get(admin_api, headers=staff, params={"status": "quoted"})).json()[
        "total"
    ] == 0
    listing = await client.get(admin_api, headers=staff, params={"q": "QR-000001"})
    assert listing.status_code == 200, listing.text
    [row] = listing.json()["items"]
    assert row["customer_company"] == "Acme Traders"
    assert row["supplier_id"] == str(option.option.supplier_id)

    # Staff handle quotes day to day, so they may change status too.
    changed = await client.post(
        f"{admin_api}/{created['id']}/status", headers=staff, json={"status": "quoted", "note": "x"}
    )
    assert changed.status_code == 200, changed.text
    detail = changed.json()
    assert detail["quote"]["status"] == "quoted"
    assert [h["to_status"] for h in detail["history"]] == ["requested", "quoted"]
    assert {e["kind"]: e["status"] for e in detail["emails"]} == {"quote_internal": "pending"}
    assert (detail["quote"]["reply_via"], detail["quote"]["reply_to"]) == (
        "email",
        "acme@example.com",
    )

    invalid = await client.post(
        f"{admin_api}/{created['id']}/status", headers=staff, json={"status": "requested"}
    )
    assert (invalid.status_code, invalid.json()["code"]) == (409, "invalid_status_transition")
    bogus = await client.post(
        f"{admin_api}/{created['id']}/status", headers=staff, json={"status": "bogus"}
    )
    assert bogus.status_code == 422

    emails = await client.get(f"{admin_api}/{created['id']}/emails", headers=staff)
    assert [e["to"] for e in emails.json()] == [["sales@example.com"]]
    assert (await client.get(f"{admin_api}/{uuid.uuid4()}", headers=staff)).status_code == 404

    quoted = await client.get(admin_api, headers=staff, params={"status": "quoted"})
    assert [q["id"] for q in quoted.json()["items"]] == [created["id"]]
    for params, total in (
        ({"reply_via": "email"}, 1),
        ({"reply_via": "whatsapp"}, 0),
        ({"is_backorder": "false"}, 1),
        ({"is_backorder": "true"}, 0),
    ):
        found = await client.get(admin_api, headers=staff, params=params)
        assert found.json()["total"] == total, params
    bad_filter = await client.get(admin_api, headers=staff, params={"status": "bogus"})
    assert bad_filter.status_code == 422

    # The customer sees the new status.
    mine = await client.get(f"{API}/quotes/{created['id']}", headers=customer)
    assert mine.json()["status"] == "quoted"
    assert_no_stock_leak(mine.content)


def test_openapi_schema_builds_with_the_customer_contract() -> None:
    """The mobile team builds against this schema (R-REPO-3)."""
    schema = create_app(make_settings()).openapi()
    paths = schema["paths"]
    for path in (
        "/api/v1/customer/brands",
        "/api/v1/customer/bearings",
        "/api/v1/customer/bearings/{bearing_id}",
        "/api/v1/customer/availability",
        "/api/v1/customer/quotes",
        "/api/v1/customer/quotes/{quote_id}",
        "/api/v1/admin/quotes/{quote_id}/status",
    ):
        assert path in paths, path
    create = paths["/api/v1/customer/quotes"]["post"]
    assert any(p["name"] == "Idempotency-Key" and p["required"] for p in create["parameters"])
    assert_no_stock_leak(schema)
