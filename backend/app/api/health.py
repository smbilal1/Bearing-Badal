"""Liveness and readiness probes (NFR-5). Not versioned: used by the host, not by clients."""

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

from app.api.errors import error_body
from app.db.engine import ping

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    """The process is up. Does not touch the database."""
    return {"status": "ok"}


@router.get("/readyz", response_model=None)
async def readyz(request: Request) -> dict[str, str] | JSONResponse:
    """Ready to serve traffic: the database answers."""
    timeout = request.app.state.settings.db_ready_timeout_seconds
    if await ping(request.app.state.engine, timeout_seconds=timeout):
        return {"status": "ready"}
    return JSONResponse(
        error_body("not_ready", "Database unavailable."),
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
    )
