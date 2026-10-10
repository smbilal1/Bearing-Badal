"""HTTP middleware. Lives in api/ so core/ stays free of Starlette (modules import core)."""

import re
import uuid

import structlog
from fastapi import status
from fastapi.responses import JSONResponse
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.errors import error_body
from app.core.logging import get_logger

REQUEST_ID_HEADER = "X-Request-ID"
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

log = get_logger(__name__)


class RequestIdMiddleware:
    """Binds a request ID to all log lines of a request and echoes it in the response (NFR-6).

    A client-supplied X-Request-ID is reused only if it is short and plain; otherwise a new
    one is generated, so clients cannot inject arbitrary text into logs.

    Unhandled exceptions are logged and turned into the standard 500 body here, while the
    request ID is still bound; Starlette's outer error handler would run after it is cleared.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = (
            dict(scope["headers"]).get(REQUEST_ID_HEADER.lower().encode(), b"").decode("latin-1")
        )
        request_id = incoming if _VALID_REQUEST_ID.match(incoming) else uuid.uuid4().hex
        response_started = False

        async def send_with_request_id(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
                MutableHeaders(scope=message).append(REQUEST_ID_HEADER, request_id)
            await send(message)

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception as exc:
            log.exception("unhandled_error", error=type(exc).__name__)
            if response_started:
                raise
            response = JSONResponse(
                error_body("internal_error", "Something went wrong. Please try again later."),
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                headers={REQUEST_ID_HEADER: request_id},
            )
            await response(scope, receive, send)
        finally:
            structlog.contextvars.clear_contextvars()
