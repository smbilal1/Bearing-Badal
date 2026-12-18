from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx
import pytest
from asgi_lifespan import LifespanManager
from fastapi import FastAPI

from app.core.config import Settings
from app.main import create_app

# Nothing listens on port 1: the app must start anyway and report "not ready".
UNREACHABLE_DB_URL = "postgresql+asyncpg://user:pass@127.0.0.1:1/none"


def make_settings(**overrides: Any) -> Settings:
    """Settings for unit tests: no .env file, unreachable database, fast timeouts."""
    values: dict[str, Any] = {
        "env": "dev",
        "database_url": UNREACHABLE_DB_URL,
        "database_url_direct": UNREACHABLE_DB_URL,
        "db_connect_retries": 1,
        "db_connect_timeout_seconds": 1,
        "log_level": "WARNING",
        "token_hash_pepper": "test-pepper",
        # No background sends against the unreachable database; tests that cover sending
        # now turn it on (tests/unit/test_email_kicker.py).
        "email_send_immediately": False,
        "admin_portal_url": "https://admin.example.com",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


@pytest.fixture
def settings_factory() -> Callable[..., Settings]:
    return make_settings


async def start_client(
    app: FastAPI, *, raise_app_exceptions: bool = True
) -> AsyncIterator[httpx.AsyncClient]:
    # Startup waits for the database; a Neon branch waking from scale-to-zero in a far region
    # needs more than asgi-lifespan's default 5 seconds.
    async with LifespanManager(app, startup_timeout=60) as manager:
        transport = httpx.ASGITransport(app=manager.app, raise_app_exceptions=raise_app_exceptions)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield client


@pytest.fixture
async def app() -> FastAPI:
    return create_app(make_settings())


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    async for c in start_client(app):
        yield c
