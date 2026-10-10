import httpx

from app.main import create_app
from tests.conftest import make_settings, start_client


async def test_request_id_is_generated(client: httpx.AsyncClient) -> None:
    response = await client.get("/healthz")
    assert len(response.headers["X-Request-ID"]) == 32


async def test_plain_request_id_is_echoed(client: httpx.AsyncClient) -> None:
    response = await client.get("/healthz", headers={"X-Request-ID": "abc-123"})
    assert response.headers["X-Request-ID"] == "abc-123"


async def test_unsafe_request_id_is_replaced(client: httpx.AsyncClient) -> None:
    response = await client.get("/healthz", headers={"X-Request-ID": "bad id\twith spaces"})
    assert response.headers["X-Request-ID"] != "bad id\twith spaces"


async def test_openapi_enabled_outside_prod(client: httpx.AsyncClient) -> None:
    assert (await client.get("/openapi.json")).status_code == 200


async def test_openapi_disabled_in_prod() -> None:
    app = create_app(make_settings(env="prod"))
    async for client in start_client(app):
        assert (await client.get("/openapi.json")).status_code == 404
        assert (await client.get("/docs")).status_code == 404


async def test_cors_allows_only_configured_origins() -> None:
    app = create_app(make_settings(cors_origins="https://admin.example.com"))
    async for client in start_client(app):
        allowed = await client.get("/healthz", headers={"Origin": "https://admin.example.com"})
        other = await client.get("/healthz", headers={"Origin": "https://evil.example.com"})
    assert allowed.headers["access-control-allow-origin"] == "https://admin.example.com"
    assert "access-control-allow-origin" not in other.headers
