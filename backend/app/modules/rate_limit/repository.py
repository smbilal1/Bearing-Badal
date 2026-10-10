from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.rate_limit.models import RateLimitCounter


class RateLimitRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def increment(self, key: str, window_start: datetime, expires_at: datetime) -> int:
        """Atomically add one to the window's counter and return the new count."""
        stmt = (
            insert(RateLimitCounter)
            .values(key=key, window_start=window_start, count=1, expires_at=expires_at)
            .on_conflict_do_update(
                index_elements=[RateLimitCounter.key, RateLimitCounter.window_start],
                set_={"count": RateLimitCounter.count + 1},
            )
            .returning(RateLimitCounter.count)
        )
        return (await self.session.execute(stmt)).scalar_one()

    async def count(self, key: str, window_start: datetime) -> int:
        stmt = select(RateLimitCounter.count).where(
            RateLimitCounter.key == key, RateLimitCounter.window_start == window_start
        )
        return (await self.session.execute(stmt)).scalar_one_or_none() or 0

    async def reset(self, key: str) -> None:
        await self.session.execute(delete(RateLimitCounter).where(RateLimitCounter.key == key))

    async def purge_expired(self, now: datetime) -> int:
        result = await self.session.execute(
            delete(RateLimitCounter).where(RateLimitCounter.expires_at < now)
        )
        return int(getattr(result, "rowcount", 0) or 0)
