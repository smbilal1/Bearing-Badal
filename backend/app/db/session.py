"""Session factory. One AsyncSession per HTTP request or per worker job (ARCHITECTURE.md §4.1).

Services decide when to commit. A session closed without commit rolls back.
"""

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
