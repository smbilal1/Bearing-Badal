"""Sending queued emails, shared by the outbox worker and the API.

Every email is first written to the outbox in the same transaction as the change that caused it
(a quote, a sign-up code). Then:

- the API sends it straight away, in the background, after answering the request
  (EmailKicker, so customers get sign-up codes and sales get quote alerts immediately);
- the outbox worker polls every OUTBOX_POLL_INTERVAL_SECONDS as the safety net: it retries
  failed sends and picks up anything the API did not finish (a restart mid-send, SMTP down).

Both claim rows with a lease and SKIP LOCKED (OutboxRepository.claim), so a message is never
sent by both, and both API processes (uvicorn --workers) can kick at the same time.
"""

import asyncio
import contextlib
from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import container
from app.core.config import Settings
from app.core.logging import get_logger
from app.integrations.email.base import EmailSender

log = get_logger(__name__)


async def dispatch_emails(
    sessionmaker: async_sessionmaker[AsyncSession],
    settings: Settings,
    email: EmailSender,
    *,
    source: str = "worker",
) -> int:
    """Sends one batch; returns how many rows were claimed (a full batch means: go again)."""
    try:
        async with sessionmaker() as session:
            dispatcher = container.build_outbox_dispatcher(session, settings, email)
            result = await dispatcher.dispatch_email_batch()
        if result.claimed:
            log.info(
                "outbox.batch",
                source=source,
                claimed=result.claimed,
                sent=result.sent,
                retried=result.retried,
                failed=len(result.failed),
            )
        return result.claimed
    except Exception as exc:  # keep the caller alive; leases make a retry safe
        log.warning("outbox.batch_failed", source=source, error=type(exc).__name__)
        return 0


class EmailKicker:
    """Sends due emails now, in a background task, instead of waiting for the worker's poll.

    kick() never blocks and never raises. Kicks that arrive while a send is running are folded
    into one more pass, so a burst of requests starts at most one task per API process. With
    dispatch=None (EMAIL_SEND_IMMEDIATELY=false) kick() does nothing and the worker sends.
    """

    def __init__(self, dispatch: Callable[[], Awaitable[int]] | None, *, batch_size: int) -> None:
        self._dispatch = dispatch
        self._batch_size = batch_size
        self._task: asyncio.Task[None] | None = None
        self._again = False

    @property
    def enabled(self) -> bool:
        return self._dispatch is not None

    def kick(self) -> None:
        if self._dispatch is None:
            return
        if self._task is not None and not self._task.done():
            self._again = True  # the running pass may have claimed before this email was saved
            return
        self._again = False
        self._task = asyncio.create_task(self._drain(self._dispatch))

    async def _drain(self, dispatch: Callable[[], Awaitable[int]]) -> None:
        try:
            while True:
                claimed = await dispatch()
                if claimed >= self._batch_size:
                    continue  # more may be due
                if self._again:
                    self._again = False
                    continue
                return
        except Exception as exc:  # the worker's next poll sends whatever is left
            log.warning("outbox.kick_failed", error=type(exc).__name__)

    async def aclose(self, timeout_seconds: float) -> None:
        """On shutdown: let a running send finish, up to timeout_seconds. A send cut short
        stays leased and the worker sends it once the lease expires."""
        task = self._task
        if task is None or task.done():
            return
        try:
            await asyncio.wait_for(asyncio.shield(task), timeout_seconds)
        except TimeoutError:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
