"""FastAPI dependency providers.

Thin wrappers around app/container.py, plus request-only concerns: the current customer or
admin (guards) and the client IP. Workers and the CLI call the container directly.
"""

from collections.abc import AsyncIterator

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app import container
from app.core.config import Settings
from app.core.exceptions import AccessDeniedError, UnauthenticatedError
from app.email_dispatch import EmailKicker
from app.modules.app_config.service import AppConfigService
from app.modules.auth.admin_reset import AdminPasswordResetService
from app.modules.auth.service import AdminPrincipal, AuthService, CustomerPrincipal
from app.modules.auth.signup import SignupService
from app.modules.availability.service import AvailabilityService
from app.modules.catalog.admin_service import CatalogAdminService
from app.modules.catalog.import_service import CatalogImportService
from app.modules.catalog.service import CatalogService
from app.modules.customers.admin_service import CustomerAdminService
from app.modules.customers.service import CustomerService
from app.modules.overview.service import AdminOverviewService
from app.modules.quotes.admin_service import QuoteAdminService
from app.modules.quotes.service import QuoteService
from app.modules.suppliers.admin_service import SupplierAdminService

_bearer = HTTPBearer(auto_error=False)


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


READ_METHODS = frozenset({"GET", "HEAD"})


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """One session per request; the service commits, anything uncommitted is rolled back.

    GET/HEAD requests only read (plus the auth last-used touch, one UPDATE), so they use an
    autocommit session: no BEGIN/ROLLBACK round trips. Never add a multi-statement write or a
    row lock (FOR UPDATE) to a GET route.
    """
    factory = (
        request.app.state.read_sessionmaker
        if request.method in READ_METHODS
        else request.app.state.sessionmaker
    )
    async with factory() as session:
        yield session


_NO_KICKER = EmailKicker(None, batch_size=1)


def get_email_kicker(request: Request) -> EmailKicker:
    """Call kick() after a service has committed outbox emails, to send them now."""
    kicker: EmailKicker = getattr(request.app.state, "email_kicker", _NO_KICKER)
    return kicker


def get_client_ip(request: Request) -> str:
    """Behind a proxy, run uvicorn with --proxy-headers and --forwarded-allow-ips so this is
    the real client address, not the proxy's (login lockout per IP depends on it)."""
    return request.client.host if request.client else "unknown"


# --- Services ----------------------------------------------------------------------------


def get_auth_service(
    session: AsyncSession = Depends(get_session), settings: Settings = Depends(get_app_settings)
) -> AuthService:
    return container.build_auth_service(session, settings)


def get_signup_service(
    session: AsyncSession = Depends(get_session), settings: Settings = Depends(get_app_settings)
) -> SignupService:
    return container.build_signup_service(session, settings)


def get_admin_password_reset_service(
    session: AsyncSession = Depends(get_session), settings: Settings = Depends(get_app_settings)
) -> AdminPasswordResetService:
    return container.build_admin_password_reset_service(session, settings)


def get_customer_service(session: AsyncSession = Depends(get_session)) -> CustomerService:
    return container.build_customer_service(session)


def get_customer_admin_service(
    session: AsyncSession = Depends(get_session), settings: Settings = Depends(get_app_settings)
) -> CustomerAdminService:
    return container.build_customer_admin_service(session, settings)


def get_app_config_service(session: AsyncSession = Depends(get_session)) -> AppConfigService:
    return container.build_app_config_service(session)


def get_supplier_admin_service(
    session: AsyncSession = Depends(get_session),
) -> SupplierAdminService:
    return container.build_supplier_admin_service(session)


def get_catalog_admin_service(session: AsyncSession = Depends(get_session)) -> CatalogAdminService:
    return container.build_catalog_admin_service(session)


def get_catalog_import_service(
    session: AsyncSession = Depends(get_session),
) -> CatalogImportService:
    return container.build_catalog_import_service(session)


def get_catalog_service(session: AsyncSession = Depends(get_session)) -> CatalogService:
    return container.build_catalog_service(session)


def get_availability_service(
    session: AsyncSession = Depends(get_session), settings: Settings = Depends(get_app_settings)
) -> AvailabilityService:
    return container.build_availability_service(session, settings)


def get_quote_service(
    session: AsyncSession = Depends(get_session), settings: Settings = Depends(get_app_settings)
) -> QuoteService:
    return container.build_quote_service(session, settings)


def get_quote_admin_service(session: AsyncSession = Depends(get_session)) -> QuoteAdminService:
    return container.build_quote_admin_service(session)


def get_admin_overview_service(request: Request) -> AdminOverviewService:
    """Read-only, and its reads run concurrently in their own (autocommit) sessions."""
    return container.build_admin_overview_service(request.app.state.read_sessionmaker)


# --- Guards (ARCHITECTURE.md §4.9) --------------------------------------------------------


def _bearer_token(credentials: HTTPAuthorizationCredentials | None) -> str:
    if credentials is None or not credentials.credentials:
        raise UnauthenticatedError()
    return credentials.credentials


async def get_current_customer(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    auth: AuthService = Depends(get_auth_service),
) -> CustomerPrincipal:
    """Active customer with a live session; checked on every request (FR-AUTH-2)."""
    return await auth.authenticate_customer(_bearer_token(credentials))


async def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    auth: AuthService = Depends(get_auth_service),
) -> AdminPrincipal:
    """Admin or staff with a live session."""
    return await auth.authenticate_admin(_bearer_token(credentials))


async def require_admin_role(
    principal: AdminPrincipal = Depends(get_current_admin),
) -> AdminPrincipal:
    """Full admins only; staff get 403 (FR-AUTH-7)."""
    if not principal.is_admin:
        raise AccessDeniedError("This action requires the admin role.", code="admin_role_required")
    return principal
