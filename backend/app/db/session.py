"""Session factory. One AsyncSession per HTTP request or per worker job (ARCHITECTURE.md §4.1).

Services decide when to commit. A session closed without commit rolls back.
"""

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False, autoflush=False)


def create_read_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """For GET requests: autocommit, so no BEGIN and no closing ROLLBACK are sent (two database
    round trips per request, added 2026-11-26). Each statement is its own transaction, so use
    it only where a request reads, or writes at most one statement (the auth last-used touch).
    """
    return create_sessionmaker(engine.execution_options(isolation_level="AUTOCOMMIT"))
