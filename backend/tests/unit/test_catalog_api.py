"""Admin catalog, supplier and import routes over HTTP, with services backed by fakes."""

from collections.abc import AsyncIterator

import httpx
import pytest

from app.api import deps
from app.main import create_app
from tests.conftest import make_settings, start_client
from tests.fakes import World

ADMIN_PASSWORD = "admin password 1"
API = "/api/v1/admin"


@pytest.fixture
def world() -> World:
    return World()


@pytest.fixture
async def client(world: World) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(make_settings())
    app.dependency_overrides[deps.get_auth_service] = world.auth_service
    app.dependency_overrides[deps.get_catalog_admin_service] = world.catalog_admin_service
    app.dependency_overrides[deps.get_supplier_admin_service] = world.supplier_admin_service
    app.dependency_overrides[deps.get_catalog_import_service] = world.catalog_import_service
    async for c in start_client(app):
        yield c


async def login(client: httpx.AsyncClient, world: World, role: str = "admin") -> dict[str, str]:
    email = f"{role}@example.com"
    await world.admin(email=email, role=role)
    response = await client.post(
        f"{API}/auth/login", json={"email": email, "password": ADMIN_PASSWORD}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def seed_option(client: httpx.AsyncClient, auth: dict[str, str]) -> dict[str, object]:
    brand = (await client.post(f"{API}/brands", headers=auth, json={"name": "SKF"})).json()
    supplier = (
        await client.post(
            f"{API}/suppliers",
            headers=auth,
            json={"name": "KBH", "emails": [{"email": "sales@kbh.example"}]},
        )
    ).json()
    bearing = (
        await client.post(f"{API}/bearings", headers=auth, json={"number": "6205-2RS"})
    ).json()
    response = await client.post(
        f"{API}/options",
        headers=auth,
        json={
            "bearing_id": bearing["id"],
            "brand_id": brand["id"],
            "supplier_id": supplier["id"],
            "type": "2RS",
            "stock": 25,
        },
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


async def test_catalog_requires_an_admin_token(client: httpx.AsyncClient) -> None:
    for path in ("/brands", "/bearings", "/options", "/suppliers", "/imports"):
        assert (await client.get(f"{API}{path}")).status_code == 401


async def test_admin_builds_catalog_and_sees_stock(client: httpx.AsyncClient, world: World) -> None:
    auth = await login(client, world)
    option = await seed_option(client, auth)
    assert option["stock"] == 25
    assert option["brand"]["name"] == "SKF"  # type: ignore[index]

    stock = await client.patch(
        f"{API}/options/{option['id']}/stock", headers=auth, json={"stock": 30}
    )
    assert stock.status_code == 200 and stock.json()["stock"] == 30

    found = await client.get(f"{API}/bearings", headers=auth, params={"q": "6205 2rs"})
    assert found.json()["total"] == 1
    detail = await client.get(f"{API}/bearings/{option['bearing_id']}", headers=auth)
    assert detail.json()["options"][0]["stock"] == 30

    supplier = (await client.get(f"{API}/suppliers", headers=auth)).json()["items"][0]
    assert [e["email"] for e in supplier["emails"]] == ["sales@kbh.example"]


async def test_staff_can_read_but_not_change_catalog(
    client: httpx.AsyncClient, world: World
) -> None:
    admin = await login(client, world)
    option = await seed_option(client, admin)
    staff = await login(client, world, role="staff")

    assert (await client.get(f"{API}/options/{option['id']}", headers=staff)).status_code == 200
    writes = [
        client.post(f"{API}/brands", headers=staff, json={"name": "FAG"}),
        client.patch(f"{API}/options/{option['id']}/stock", headers=staff, json={"stock": 1}),
        client.patch(f"{API}/options/{option['id']}", headers=staff, json={"is_active": False}),
        client.post(f"{API}/bearings", headers=staff, json={"number": "6206"}),
        client.post(f"{API}/suppliers", headers=staff, json={"name": "Other"}),
        client.get(f"{API}/imports", headers=staff),
    ]
    for request in writes:
        response = await request
        assert response.status_code == 403, response.text
        assert response.json()["code"] == "admin_role_required"


async def test_validation_and_conflict_errors(client: httpx.AsyncClient, world: World) -> None:
    auth = await login(client, world)
    option = await seed_option(client, auth)
    negative = await client.patch(
        f"{API}/options/{option['id']}/stock", headers=auth, json={"stock": -5}
    )
    assert negative.status_code == 422
    duplicate = await client.post(f"{API}/bearings", headers=auth, json={"number": "6205 2rs"})
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "bearing_number_taken"


async def test_import_upload_preview_apply_revert(client: httpx.AsyncClient, world: World) -> None:
    auth = await login(client, world)
    await client.post(f"{API}/brands", headers=auth, json={"name": "SKF"})
    await client.post(f"{API}/suppliers", headers=auth, json={"name": "KBH"})
    content = b"bearing_number,brand,supplier,stock\n6205,SKF,KBH,10\n6206,SKF,KBH,x\n"

    preview = await client.post(
        f"{API}/imports", headers=auth, files={"file": ("cat.csv", content, "text/csv")}
    )
    assert preview.status_code == 201, preview.text
    body = preview.json()
    assert (body["status"], body["rows_ok"], body["rows_error"]) == ("previewed", 1, 1)
    assert body["errors"] == [
        {"line": 3, "column": "stock", "message": "Stock must be a whole number, 0 or more."}
    ]
    refused = await client.post(f"{API}/imports/{body['id']}/apply", headers=auth)
    assert refused.status_code == 409

    good = await client.post(
        f"{API}/imports",
        headers=auth,
        files={"file": ("cat.csv", b"bearing_number,brand,supplier,stock\n6205,SKF,KBH,10\n")},
    )
    applied = await client.post(f"{API}/imports/{good.json()['id']}/apply", headers=auth)
    assert applied.status_code == 200 and applied.json()["status"] == "applied"
    assert applied.json()["summary"]["options_created"] == 1

    listed = await client.get(f"{API}/imports", headers=auth)
    assert listed.json()["total"] == 2
    reverted = await client.post(f"{API}/imports/{good.json()['id']}/revert", headers=auth)
    assert reverted.json()["status"] == "reverted"


async def test_import_rejects_unsupported_files(client: httpx.AsyncClient, world: World) -> None:
    auth = await login(client, world)
    response = await client.post(
        f"{API}/imports", headers=auth, files={"file": ("cat.pdf", b"%PDF", "application/pdf")}
    )
    assert response.status_code == 422
    assert response.json()["code"] == "import_unsupported_format"
