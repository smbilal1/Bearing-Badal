"""Outbox dispatch (FR-MAIL-4, NFR-B6, ARCHITECTURE.md §4.4): claim, send outside any
transaction, then mark sent, retry later with exponential backoff, or fail.

At-least-once delivery: if the worker dies after the provider accepted a message but before
the row is marked sent, the lease expires and the message is sent again.
"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.core.clock import Clock, utcnow
from app.core.config import Settings
from app.core.logging import get_logger
from app.core.uow import UnitOfWork
from app.integrations.email.base import EmailMessage, EmailSender, EmailSendError
from app.modules.notifications.models import OutboxMessage
from app.modules.notifications.repository import OutboxRepository

log = get_logger(__name__)

MAX_BACKOFF = timedelta(hours=1)
MAX_ERROR_LENGTH = 500


@dataclass(frozen=True)
class OutboxPolicy:
    batch_size: int
    lease: timedelta
    max_attempts: int
    retry_base: timedelta
    send_timeout_seconds: float

    @classmethod
    def from_settings(cls, settings: Settings) -> "OutboxPolicy":
        return cls(
            batch_size=settings.outbox_batch_size,
            lease=timedelta(seconds=settings.outbox_lease_seconds),
            max_attempts=settings.outbox_max_attempts,
            retry_base=timedelta(seconds=settings.outbox_retry_base_seconds),
            send_timeout_seconds=settings.email_send_timeout_seconds,
        )

    def backoff(self, attempts: int) -> timedelta:
        """30 s, 1 min, 2 min, ... capped at one hour (with the default base)."""
        exponent = min(max(attempts - 1, 0), 20)  # bounded: timedelta overflows on huge values
        delay: timedelta = self.retry_base * (2**exponent)
        return min(delay, MAX_BACKOFF)


@dataclass
class BatchResult:
    claimed: int = 0
    sent: int = 0
    retried: int = 0
    failed: list[str] = field(default_factory=list)


def email_from_payload(payload: dict[str, object]) -> EmailMessage:
    def addresses(key: str) -> list[str]:
        value = payload.get(key) or []
        return [str(a) for a in value] if isinstance(value, list) else []

    return EmailMessage(
        to=addresses("to"),
        cc=addresses("cc"),
        subject=str(payload.get("subject", "")),
        body_text=str(payload.get("body_text", "")),
        body_html=str(payload.get("body_html", "")),
    )


class OutboxDispatcher:
    def __init__(
        self,
        *,
        uow: UnitOfWork,
        outbox: OutboxRepository,
        email: EmailSender,
        policy: OutboxPolicy,
        clock: Clock = utcnow,
    ) -> None:
        self.uow = uow
        self.outbox = outbox
        self.email = email
        self.policy = policy
        self.clock = clock

    async def dispatch_email_batch(self) -> BatchResult:
        """One claim of up to batch_size email rows. WhatsApp rows are left for B5's sender."""
        now = self.clock()
        await self.outbox.fail_abandoned(
            channel="email", now=now, max_attempts=self.policy.max_attempts
        )
        lease_until = now + self.policy.lease
        claimed = await self.outbox.claim(
            channel="email",
            now=now,
            lease_until=lease_until,
            max_attempts=self.policy.max_attempts,
            limit=self.policy.batch_size,
        )
        await self.uow.commit()  # release row locks before any provider call

        result = BatchResult(claimed=len(claimed))
        for message in claimed:
            await self._send_one(message, lease_until, result)
        return result

    async def _send_one(
        self, message: OutboxMessage, lease_until: datetime, result: BatchResult
    ) -> None:
        """lease_until is the lease this batch claimed with; finish() only applies under it."""
        email = email_from_payload(message.payload)
        try:
            if not email.to:
                raise EmailSendError("No recipient address.", permanent=True)
            async with asyncio.timeout(self.policy.send_timeout_seconds):
                provider_id = await self.email.send(email)
        except Exception as exc:  # any provider failure becomes a retry or a failure
            await self._record_failure(message, lease_until, exc, result)
            return
        if await self.outbox.finish(
            message.id,
            lease_until,
            status="sent",
            sent_at=self.clock(),
            provider_message_id=provider_id,
            last_error=None,
        ):
            result.sent += 1
        else:
            log.warning("outbox.lease_lost", outbox_id=str(message.id))
        await self.uow.commit()

    async def _record_failure(
        self,
        message: OutboxMessage,
        lease_until: datetime,
        exc: Exception,
        result: BatchResult,
    ) -> None:
        error = _describe(exc)
        permanent = isinstance(exc, EmailSendError) and exc.permanent
        if permanent or message.attempts >= self.policy.max_attempts:
            await self.outbox.finish(message.id, lease_until, status="failed", last_error=error)
            result.failed.append(str(message.id))
            log.error(
                "outbox.failed",
                outbox_id=str(message.id),
                kind=message.kind,
                attempts=message.attempts,
                error=error,
            )
        else:
            await self.outbox.finish(
                message.id,
                lease_until,
                status="pending",
                last_error=error,
                next_attempt_at=self.clock() + self.policy.backoff(message.attempts),
            )
            result.retried += 1
            log.warning(
                "outbox.retry",
                outbox_id=str(message.id),
                kind=message.kind,
                attempts=message.attempts,
                error=error,
            )
        await self.uow.commit()


def _describe(exc: Exception) -> str:
    if isinstance(exc, TimeoutError):
        return "Timed out waiting for the email provider."
    text = str(exc) or type(exc).__name__
    return text[:MAX_ERROR_LENGTH]
