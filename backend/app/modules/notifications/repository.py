"""Outbox SQL (DATABASE.md §6): lease-based claim with SKIP LOCKED, and lease-checked finish.

No transaction is held open while a message is sent: claim commits, the provider call runs
outside any transaction, and the finish is a separate short transaction.
"""

import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import and_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.models import OutboxMessage


class OutboxRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_all(self, messages: Sequence[OutboxMessage]) -> None:
        self.session.add_all(messages)

    async def list_for_quote(self, quote_id: uuid.UUID) -> list[OutboxMessage]:
        stmt = (
            select(OutboxMessage)
            .where(OutboxMessage.quote_id == quote_id)
            .order_by(OutboxMessage.created_at, OutboxMessage.kind)
        )
        return list((await self.session.execute(stmt)).scalars())

    async def claim(
        self,
        *,
        channel: str,
        now: datetime,
        lease_until: datetime,
        max_attempts: int,
        limit: int,
    ) -> list[OutboxMessage]:
        """Due rows, plus rows whose lease expired (their worker died), marked 'sending' under a
        new lease. SKIP LOCKED lets several workers claim side by side."""
        due = (
            select(OutboxMessage.id)
            .where(
                OutboxMessage.channel == channel,
                OutboxMessage.attempts < max_attempts,
                or_(
                    and_(OutboxMessage.status == "pending", OutboxMessage.next_attempt_at <= now),
                    and_(OutboxMessage.status == "sending", OutboxMessage.locked_until < now),
                ),
            )
            .order_by(OutboxMessage.next_attempt_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        stmt = (
            update(OutboxMessage)
            .where(OutboxMessage.id.in_(due.scalar_subquery()))
            .values(
                status="sending",
                locked_until=lease_until,
                attempts=OutboxMessage.attempts + 1,
            )
            .returning(OutboxMessage)
            # Refresh rows this session already holds (e.g. created in the same session), or
            # callers would see the old status, attempts and lease.
            .execution_options(synchronize_session=False, populate_existing=True)
        )
        return list((await self.session.execute(stmt)).scalars())

    async def fail_abandoned(self, *, channel: str, now: datetime, max_attempts: int) -> int:
        """Rows whose last allowed attempt died mid-send are never retried: mark them failed so
        a message that crashes the worker cannot loop forever."""
        stmt = (
            update(OutboxMessage)
            .where(
                OutboxMessage.channel == channel,
                OutboxMessage.status == "sending",
                OutboxMessage.locked_until < now,
                OutboxMessage.attempts >= max_attempts,
            )
            .values(
                status="failed",
                locked_until=None,
                last_error="Gave up: the worker stopped while sending, too many times.",
            )
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        return int(getattr(result, "rowcount", 0) or 0)

    async def finish(self, message_id: uuid.UUID, lease_until: datetime, **values: object) -> bool:
        """Applies the outcome only if this worker still holds the lease. False means the lease
        expired and another worker reclaimed the row; its outcome wins."""
        stmt = (
            update(OutboxMessage)
            .where(
                OutboxMessage.id == message_id,
                OutboxMessage.status == "sending",
                OutboxMessage.locked_until == lease_until,
            )
            .values(locked_until=None, **values)
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        return bool(getattr(result, "rowcount", 0))
