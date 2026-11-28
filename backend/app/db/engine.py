"""Async engine for Neon Postgres. All Neon-specific settings live here (ARCHITECTURE.md §4.1).

The pooled Neon URL goes through PgBouncer in transaction mode, so prepared statements must
not be cached per connection: asyncpg's own cache and SQLAlchemy's asyncpg cache are both
disabled, and statement names are made unique.

Stale connections (Neon closes idle ones on scale-to-zero) are caught by a ping, but only for a
connection that sat idle in the pool for IDLE_PING_SECONDS: a ping on every checkout costs one
database round trip per request (changed 2026-11-26; previously pool_pre_ping).
"""

import asyncio
import time
from typing import Any
from uuid import uuid4

from sqlalchemy import event, exc, text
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


# A connection idle longer than this is pinged before use; busy connections are not.
IDLE_PING_SECONDS = 30
# Reconnecting is expensive (TLS + auth, several round trips), so connections live long; the
# idle ping replaces short recycling as the guard against connections Neon has closed.
POOL_RECYCLE_SECONDS = 3600
_IDLE_SINCE = "idle_since"


def create_engine(
    url: str,
    *,
    pool_size: int = 5,
    max_overflow: int = 5,
    connect_timeout_seconds: float = 10,
    idle_ping_seconds: float = IDLE_PING_SECONDS,
) -> AsyncEngine:
    engine = create_async_engine(
        url,
        pool_size=pool_size,
        max_overflow=max_overflow,
        pool_recycle=POOL_RECYCLE_SECONDS,
        connect_args=pgbouncer_connect_args(connect_timeout_seconds),
    )
    install_idle_ping(engine, idle_ping_seconds)
    return engine


def install_idle_ping(engine: AsyncEngine, idle_seconds: float) -> None:
    """Ping a pooled connection before use only if it was idle for idle_seconds. A failed ping
    raises DisconnectionError, which makes the pool discard it and hand out a fresh one."""
    pool = engine.sync_engine.pool
    dialect = engine.sync_engine.dialect

    @event.listens_for(pool, "checkin")
    def _remember_checkin(dbapi_connection: Any, record: Any) -> None:
        record.info[_IDLE_SINCE] = time.monotonic()

    @event.listens_for(pool, "checkout")
    def _ping_if_idle(dbapi_connection: Any, record: Any, proxy: Any) -> None:
        since = record.info.get(_IDLE_SINCE)
        if since is None or time.monotonic() - since < idle_seconds:
            return  # new connection, or used moments ago
        try:
            alive = dialect.do_ping(dbapi_connection)
        except Exception as error:
            raise exc.DisconnectionError("Idle connection failed its ping.") from error
        if alive is False:
            raise exc.DisconnectionError("Idle connection failed its ping.")


async def ping(engine: AsyncEngine, timeout_seconds: float = 2) -> bool:
    """True if the database answers a trivial query within the timeout."""
    try:
        async with asyncio.timeout(timeout_seconds), engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as exc:
        log.warning("db.ping_failed", error=type(exc).__name__)
        return False
    return True


async def warm_pool(engine: AsyncEngine, connections: int) -> None:
    """Open `connections` pooled connections at once, so the first requests (e.g. the admin
    overview's concurrent reads) do not each pay for a new connection (TLS + auth, several
    round trips). Best effort: failures are logged and ignored."""

    async def open_one() -> None:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
            await asyncio.sleep(0.5)  # hold it, so the others must open their own

    results = await asyncio.gather(
        *(open_one() for _ in range(connections)), return_exceptions=True
    )
    failed = sum(isinstance(r, BaseException) for r in results)
    log.info("db.pool_warmed", connections=connections - failed, failed=failed)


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
