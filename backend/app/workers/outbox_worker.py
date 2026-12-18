"""Outbox worker entry point. Run with: python -m app.workers.outbox_worker

Sends queued outbox emails every OUTBOX_POLL_INTERVAL_SECONDS (DATABASE.md §6) and runs
housekeeping (purging expired rate-limit windows) every housekeeping interval. The API sends new
emails immediately (app/email_dispatch.py); this poll is the safety net that retries failures and
picks up anything the API did not finish.
"""

import asyncio
import contextlib
import signal
import time
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import container
from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.engine import create_engine, wait_for_db
from app.db.session import create_sessionmaker
from app.email_dispatch import dispatch_emails
from app.modules.auth.repository import AdminPasswordResetRepository
from app.modules.customers.repository import PendingSignupRepository
from app.modules.rate_limit.repository import RateLimitRepository

log = get_logger(__name__)


async def housekeeping(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    try:
        async with sessionmaker() as session:
            now = utcnow()
            purged = await RateLimitRepository(session).purge_expired(now)
            # Unverified sign-ups whose code expired over a day ago.
            signups = await PendingSignupRepository(session).purge_expired(now - timedelta(days=1))
            # Admin password reset links that expired over a day ago.
            resets = await AdminPasswordResetRepository(session).purge_expired(
                now - timedelta(days=1)
            )
            await session.commit()
        log.info(
            "housekeeping.done",
            rate_limit_rows_purged=purged,
            pending_signups_purged=signups,
            admin_resets_purged=resets,
        )
    except Exception as exc:  # keep the worker alive; try again next interval
        log.warning("housekeeping.failed", error=type(exc).__name__)


async def run(stop: asyncio.Event) -> None:
    settings = get_settings()
    email = container.build_email_sender(settings)  # fails fast on a bad provider config
    engine = create_engine(
        settings.database_url.get_secret_value(),
        pool_size=2,
        max_overflow=0,
        connect_timeout_seconds=settings.db_connect_timeout_seconds,
    )
    sessionmaker = create_sessionmaker(engine)  # one session per job
    next_housekeeping = time.monotonic()
    try:
        await wait_for_db(
            engine,
            retries=settings.db_connect_retries,
            timeout_seconds=settings.db_connect_timeout_seconds,
        )
        log.info("outbox_worker.started")
        while not stop.is_set():
            if time.monotonic() >= next_housekeeping:
                await housekeeping(sessionmaker)
                next_housekeeping = time.monotonic() + settings.housekeeping_interval_seconds
            claimed = await dispatch_emails(sessionmaker, settings, email)
            if claimed >= settings.outbox_batch_size:
                continue  # more may be due: no pause
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=settings.outbox_poll_interval_seconds)
    finally:
        await engine.dispose()
        log.info("outbox_worker.stopped")


async def main() -> None:
    configure_logging(get_settings().log_level)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        # Not supported on Windows; Ctrl+C then raises KeyboardInterrupt instead.
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(sig, stop.set)
    await run(stop)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())
