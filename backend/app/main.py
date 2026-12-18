"""App factory. Run with: uvicorn app.main:create_app --factory"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import container
from app.api.errors import register_exception_handlers
from app.api.health import router as health_router
from app.api.middleware import RequestIdMiddleware
from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.db.engine import create_engine, wait_for_db, warm_pool
from app.db.session import create_read_sessionmaker, create_sessionmaker
from app.email_dispatch import EmailKicker, dispatch_emails


def build_email_kicker(
    settings: Settings, sessionmaker: async_sessionmaker[AsyncSession]
) -> EmailKicker:
    if not settings.email_send_immediately:
        return EmailKicker(None, batch_size=settings.outbox_batch_size)
    sender = container.build_email_sender(settings)  # fails fast on a bad provider config

    async def dispatch() -> int:
        return await dispatch_emails(sessionmaker, settings, sender, source="api")

    return EmailKicker(dispatch, batch_size=settings.outbox_batch_size)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine(
            settings.database_url.get_secret_value(),
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            connect_timeout_seconds=settings.db_connect_timeout_seconds,
        )
        app.state.engine = engine
        app.state.sessionmaker = create_sessionmaker(engine)
        app.state.read_sessionmaker = create_read_sessionmaker(engine)
        app.state.email_kicker = build_email_kicker(settings, app.state.sessionmaker)
        ready = await wait_for_db(
            engine,
            retries=settings.db_connect_retries,
            timeout_seconds=settings.db_connect_timeout_seconds,
        )
        # Open a few more connections in the background; startup does not wait for them.
        warming = (
            asyncio.create_task(warm_pool(engine, min(4, settings.db_pool_size))) if ready else None
        )
        try:
            yield
        finally:
            if warming is not None and not warming.done():
                warming.cancel()
            await app.state.email_kicker.aclose(settings.email_send_timeout_seconds)
            await engine.dispose()

    docs_enabled = not settings.is_prod  # NFR-B7: OpenAPI docs outside prod only
    app = FastAPI(
        title="Bearings Platform API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if docs_enabled else None,
        redoc_url=None,
        openapi_url="/openapi.json" if docs_enabled else None,
    )
    app.state.settings = settings

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    app.add_middleware(RequestIdMiddleware)

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(api_router)
    return app
