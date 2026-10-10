import asyncio

import pytest
from alembic import command
from sqlalchemy import text

from app.core.config import Settings
from app.db.engine import create_engine, ping
from app.main import create_app
from tests.conftest import start_client
from tests.integration.conftest import alembic_config

pytestmark = pytest.mark.integration


def test_migrations_upgrade_downgrade_upgrade(test_database_url: str) -> None:
    config = alembic_config(test_database_url)
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")

    async def check() -> list[str]:
        engine = create_engine(test_database_url)
        async with engine.connect() as conn:
            result = await conn.execute(
                text("SELECT extname FROM pg_extension WHERE extname IN ('pg_trgm', 'citext')")
            )
            names = sorted(result.scalars())
        await engine.dispose()
        return names

    assert asyncio.run(check()) == ["citext", "pg_trgm"]


async def test_engine_works_through_pgbouncer_settings(test_database_url: str) -> None:
    engine = create_engine(test_database_url)
    try:
        assert await ping(engine, timeout_seconds=15)
    finally:
        await engine.dispose()


async def test_readyz_with_real_database(
    integration_settings: Settings, test_database_url: str
) -> None:
    settings = integration_settings.model_copy(
        update={"database_url": integration_settings.test_database_url}
    )
    async for client in start_client(create_app(settings)):
        response = await client.get("/readyz")
        assert response.status_code == 200
        assert response.json() == {"status": "ready"}
