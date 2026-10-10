"""Unit of work as seen by services: the request's or job's session (ARCHITECTURE.md §4.1).

AsyncSession satisfies this protocol; tests pass an in-memory fake.
"""

from typing import Protocol


class UnitOfWork(Protocol):
    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...
