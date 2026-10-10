from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import APIRouter, FastAPI
from pydantic import BaseModel

from app.core.exceptions import (
    AccessDeniedError,
    ConflictError,
    DomainError,
    InvalidInputError,
    NotFoundError,
    RateLimitedError,
)
from app.main import create_app
from tests.conftest import make_settings, start_client

router = APIRouter()


class Body(BaseModel):
    quantity: int


ERRORS: dict[str, DomainError] = {
    "invalid": InvalidInputError(),
    "not-found": NotFoundError(),
    "denied": AccessDeniedError(),
    "conflict": ConflictError(),
    "limited": RateLimitedError(),
    "plain": DomainError("Custom message.", code="custom"),
}


@router.get("/raise/{name}")
async def raise_error(name: str) -> None:
    raise ERRORS[name]


@router.get("/boom")
async def boom() -> None:
    raise RuntimeError("internal detail that must not leak")


@router.post("/validate")
async def validate(body: Body) -> Body:
    return body


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    app: FastAPI = create_app(make_settings())
    app.include_router(router)
    # The server re-raises unhandled errors after sending the 500; only check the response.
    async for c in start_client(app, raise_app_exceptions=False):
        yield c


@pytest.mark.parametrize(
    ("name", "status", "code"),
    [
        ("invalid", 422, "invalid_input"),
        ("not-found", 404, "not_found"),
        ("denied", 403, "access_denied"),
        ("conflict", 409, "conflict"),
        ("limited", 429, "rate_limited"),
        ("plain", 400, "custom"),
    ],
)
async def test_domain_errors_map_to_json(
    client: httpx.AsyncClient, name: str, status: int, code: str
) -> None:
    response = await client.get(f"/raise/{name}")
    assert response.status_code == status
    body = response.json()
    assert body["code"] == code
    assert set(body) == {"code", "message"}


async def test_unhandled_error_hides_internals(client: httpx.AsyncClient) -> None:
    response = await client.get("/boom")
    assert response.status_code == 500
    assert response.json()["code"] == "internal_error"
    assert "internal detail" not in response.text


async def test_validation_error_does_not_echo_input(client: httpx.AsyncClient) -> None:
    response = await client.post("/validate", json={"quantity": "secret-input-value"})
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["details"][0]["loc"] == ["body", "quantity"]
    assert "secret-input-value" not in response.text


async def test_unknown_route_uses_error_shape(client: httpx.AsyncClient) -> None:
    response = await client.get("/no-such-route")
    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


async def test_unhandled_error_keeps_request_id(client: httpx.AsyncClient) -> None:
    response = await client.get("/boom", headers={"X-Request-ID": "trace-500"})
    assert response.status_code == 500
    assert response.headers.get("X-Request-ID") == "trace-500"
