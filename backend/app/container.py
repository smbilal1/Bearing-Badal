"""Plain service factories (ARCHITECTURE.md §4.2).

Each factory takes a session (the unit of work) plus settings and returns a ready service, with
no dependency on FastAPI, so HTTP routes (via app/api/deps.py), workers and the CLI build
services the same way.
"""

from datetime import timedelta
from functools import lru_cache

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.app_config.repository import AppSettingRepository
from app.modules.app_config.service import AppConfigService
from app.modules.auth.admin_service import AdminAccountService
from app.modules.auth.passwords import PasswordHasher
from app.modules.auth.repository import AdminRepository, AuthSessionRepository
from app.modules.auth.service import AuthPolicy, AuthService
from app.modules.auth.tokens import TokenHasher
from app.modules.catalog.admin_repository import CatalogAdminRepository
from app.modules.catalog.admin_service import CatalogAdminService
from app.modules.catalog.import_service import CatalogImportService
from app.modules.catalog.repository import CatalogRepository
from app.modules.customers.admin_service import CustomerAdminService
from app.modules.customers.repository import CustomerPhoneRepository, CustomerRepository
from app.modules.customers.service import CustomerService
from app.modules.rate_limit.repository import RateLimitRepository
from app.modules.rate_limit.service import RateLimiter
from app.modules.suppliers.admin_service import SupplierAdminService
from app.modules.suppliers.repository import SupplierEmailRepository, SupplierRepository


@lru_cache
def password_hasher() -> PasswordHasher:
    """One instance per process; it caches the dummy hash used for timing-safe failures."""
    return PasswordHasher()


def build_rate_limiter(session: AsyncSession) -> RateLimiter:
    return RateLimiter(RateLimitRepository(session))


def build_auth_service(session: AsyncSession, settings: Settings) -> AuthService:
    return AuthService(
        uow=session,
        customers=CustomerRepository(session),
        admins=AdminRepository(session),
        sessions=AuthSessionRepository(session),
        limiter=build_rate_limiter(session),
        passwords=password_hasher(),
        tokens=TokenHasher(settings.token_hash_pepper.get_secret_value()),
        policy=AuthPolicy.from_settings(settings),
    )


def build_customer_service(session: AsyncSession) -> CustomerService:
    return CustomerService(customers=CustomerRepository(session))


def build_customer_admin_service(session: AsyncSession, settings: Settings) -> CustomerAdminService:
    return CustomerAdminService(
        uow=session,
        customers=CustomerRepository(session),
        phones=CustomerPhoneRepository(session),
        sessions=AuthSessionRepository(session),
        passwords=password_hasher(),
        setup_code_ttl=timedelta(days=settings.setup_code_ttl_days),
    )


def build_admin_account_service(session: AsyncSession) -> AdminAccountService:
    return AdminAccountService(
        uow=session, admins=AdminRepository(session), passwords=password_hasher()
    )


def build_app_config_service(session: AsyncSession) -> AppConfigService:
    return AppConfigService(uow=session, settings=AppSettingRepository(session))


def build_supplier_admin_service(session: AsyncSession) -> SupplierAdminService:
    return SupplierAdminService(
        uow=session,
        suppliers=SupplierRepository(session),
        emails=SupplierEmailRepository(session),
    )


def build_catalog_admin_service(session: AsyncSession) -> CatalogAdminService:
    return CatalogAdminService(
        uow=session,
        catalog=CatalogRepository(session),
        admin=CatalogAdminRepository(session),
        suppliers=SupplierRepository(session),
    )


def build_catalog_import_service(session: AsyncSession) -> CatalogImportService:
    return CatalogImportService(
        uow=session, admin=CatalogAdminRepository(session), suppliers=SupplierRepository(session)
    )
