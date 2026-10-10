"""Async engine for Neon Postgres. All Neon-specific settings live here (ARCHITECTURE.md §4.1).

The pooled Neon URL goes through PgBouncer in transaction mode, so prepared statements must
not be cached per connection: asyncpg's own cache and SQLAlchemy's asyncpg cache are both
disabled, and statement names are made unique.
"""

import asyncio
from typing import Any
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.logging import get_logger

log = get_logger(__name__)


def pgbouncer_connect_args(connect_timeout_seconds: float) -> dict[str, Any]:
    return {
        "statement_cache_size": 0,  # asyncpg cache
        "prepared_statement_cache_size": 0,  # SQLAlchemy asyncpg dialect cache
        "prepared_statement_name_func": lambda: f"__asyncpg_{uuid4()}__",
        "timeout": connect_timeout_seconds,
    }


def create_engine(
    url: str,
    *,
    pool_size: int = 5,
    max_overflow: int = 5,
    connect_timeout_seconds: float = 10,
) -> AsyncEngine:
    return create_async_engine(
        url,
        pool_size=pool_size,
        max_overflow=max_overflow,
        pool_pre_ping=True,  # Neon closes idle connections on scale-to-zero
        pool_recycle=300,
        connect_args=pgbouncer_connect_args(connect_timeout_seconds),
    )


async def ping(engine: AsyncEngine, timeout_seconds: float = 2) -> bool:
    """True if the database answers a trivial query within the timeout."""
    try:
        async with asyncio.timeout(timeout_seconds), engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as exc:
        log.warning("db.ping_failed", error=type(exc).__name__)
        return False
    return True


async def wait_for_db(
    engine: AsyncEngine, *, retries: int = 3, timeout_seconds: float = 10
) -> bool:
    """First connect with capped retries and backoff (Neon cold start). Never hangs startup.

    Returns False if the database is still unreachable; the app then starts anyway and
    /readyz reports not ready until the database is back.
    """
    for attempt in range(1, retries + 1):
        if await ping(engine, timeout_seconds):
            log.info("db.ready", attempt=attempt)
            return True
        if attempt < retries:
            await asyncio.sleep(min(2 ** (attempt - 1), 5))
    log.error("db.unreachable_at_startup", attempts=retries)
    return False
