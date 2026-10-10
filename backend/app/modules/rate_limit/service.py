"""Postgres-backed fixed-window rate limiter (ARCHITECTURE.md §4.10).

Used for login lockout (FR-AUTH-5) now, and for availability anti-probing (FR-AV-4) and the
WhatsApp webhook later. Callers commit through their unit of work.
"""

from datetime import UTC, datetime, timedelta
from typing import Protocol

from app.core.clock import Clock, utcnow


class RateLimitStore(Protocol):
    async def increment(self, key: str, window_start: datetime, expires_at: datetime) -> int: ...

    async def count(self, key: str, window_start: datetime) -> int: ...

    async def reset(self, key: str) -> None: ...


class RateLimiter:
    def __init__(self, store: RateLimitStore, clock: Clock = utcnow) -> None:
        self.store = store
        self.clock = clock

    def window_start(self, window: timedelta) -> datetime:
        seconds = int(window.total_seconds())
        epoch = int(self.clock().timestamp())
        return datetime.fromtimestamp(epoch - epoch % seconds, UTC)

    async def count(self, key: str, window: timedelta) -> int:
        return await self.store.count(key, self.window_start(window))

    async def is_exceeded(self, key: str, limit: int, window: timedelta) -> bool:
        return await self.count(key, window) >= limit

    async def hit(self, key: str, window: timedelta) -> int:
        start = self.window_start(window)
        return await self.store.increment(key, start, start + window)

    async def reset(self, key: str) -> None:
        await self.store.reset(key)
