"""Integration tests run against TEST_DATABASE_URL: a separate Neon branch, never the app's
own database. They are skipped when it is unset, and refuse to run if it points at
DATABASE_URL or DATABASE_URL_DIRECT, because they create and drop schema objects.
"""

from collections.abc import AsyncIterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import BACKEND_DIR, Settings, get_settings
from app.db.engine import create_engine


def _endpoint(url: str) -> str:
    """Host and database name, ignoring credentials and the -pooler suffix."""
    rest = url.split("@", 1)[-1].split("?", 1)[0]
    return rest.replace("-pooler.", ".", 1)


@pytest.fixture(scope="session")
def integration_settings() -> Settings:
    settings = get_settings()
    if settings.test_database_url is None:
        pytest.skip("TEST_DATABASE_URL is not set (use a separate Neon branch)")
    test_url = settings.test_database_url.get_secret_value()
    app_urls = {
        _endpoint(settings.database_url.get_secret_value()),
        _endpoint(settings.database_url_direct.get_secret_value()),
    }
    if _endpoint(test_url) in app_urls:
        pytest.fail("TEST_DATABASE_URL must not point at the application database")
    return settings


@pytest.fixture(scope="session")
def test_database_url(integration_settings: Settings) -> str:
    assert integration_settings.test_database_url is not None
    return integration_settings.test_database_url.get_secret_value()


def alembic_config(url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.attributes["database_url"] = url
    config.attributes["configure_logger"] = False
    return config


@pytest.fixture(scope="session")
def migrated_database_url(test_database_url: str) -> str:
    command.upgrade(alembic_config(test_database_url), "head")
    return test_database_url


@pytest.fixture
async def db(migrated_database_url: str) -> AsyncIterator[AsyncSession]:
    """A session inside an outer transaction that is always rolled back, so tests leave no data
    behind. Service commits only release savepoints (join_transaction_mode)."""
    engine = create_engine(migrated_database_url)
    try:
        async with engine.connect() as conn:
            outer = await conn.begin()
            session = AsyncSession(
                bind=conn,
                join_transaction_mode="create_savepoint",
                expire_on_commit=False,
                autoflush=False,
            )
            try:
                yield session
            finally:
                await session.close()
                await outer.rollback()
    finally:
        await engine.dispose()
