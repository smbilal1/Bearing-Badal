"""Plain service factories (ARCHITECTURE.md §4.2).

Each factory takes a session (the unit of work) plus settings and returns a ready service, with
no dependency on FastAPI, so HTTP routes (via app/api/deps.py), workers and the CLI build
services the same way.
"""

from datetime import timedelta
from functools import lru_cache

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.integrations.email.base import EmailSender
from app.integrations.email.fake import FakeEmailSender
from app.integrations.email.smtp import SmtpEmailSender
from app.modules.app_config.repository import AppSettingRepository
from app.modules.app_config.service import AppConfigService
from app.modules.auth.admin_reset import AdminPasswordResetService, AdminResetPolicy
from app.modules.auth.admin_service import AdminAccountService
from app.modules.auth.passwords import PasswordHasher
from app.modules.auth.repository import (
    AdminPasswordResetRepository,
    AdminRepository,
    AuthSessionRepository,
)
from app.modules.auth.service import AuthPolicy, AuthService
from app.modules.auth.signup import SignupPolicy, SignupService
from app.modules.auth.tokens import TokenHasher
from app.modules.availability.repository import AvailabilityRepository
from app.modules.availability.service import AvailabilityPolicy, AvailabilityService
from app.modules.catalog.admin_repository import CatalogAdminRepository
from app.modules.catalog.admin_service import CatalogAdminService
from app.modules.catalog.import_service import CatalogImportService
from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.service import CatalogService
from app.modules.customers.admin_service import CustomerAdminService
from app.modules.customers.repository import (
    CustomerPhoneRepository,
    CustomerRepository,
    PendingSignupRepository,
)
from app.modules.customers.service import CustomerService
from app.modules.notifications.repository import OutboxRepository
from app.modules.notifications.service import OutboxDispatcher, OutboxPolicy
from app.modules.overview.repository import OverviewRepository
from app.modules.overview.service import AdminOverviewService
from app.modules.quotes.admin_service import QuoteAdminService
from app.modules.quotes.repository import QuoteRepository
from app.modules.quotes.service import QuoteNotificationConfig, QuoteService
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


def build_signup_service(session: AsyncSession, settings: Settings) -> SignupService:
    return SignupService(
        uow=session,
        customers=CustomerRepository(session),
        pending=PendingSignupRepository(session),
        outbox=OutboxRepository(session),
        limiter=build_rate_limiter(session),
        passwords=password_hasher(),
        tokens=TokenHasher(settings.token_hash_pepper.get_secret_value()),
        auth=build_auth_service(session, settings),
        policy=SignupPolicy.from_settings(settings),
    )


def build_admin_password_reset_service(
    session: AsyncSession, settings: Settings
) -> AdminPasswordResetService:
    return AdminPasswordResetService(
        uow=session,
        admins=AdminRepository(session),
        resets=AdminPasswordResetRepository(session),
        sessions=AuthSessionRepository(session),
        outbox=OutboxRepository(session),
        limiter=build_rate_limiter(session),
        passwords=password_hasher(),
        tokens=TokenHasher(settings.token_hash_pepper.get_secret_value()),
        policy=AdminResetPolicy.from_settings(settings),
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


def build_catalog_service(session: AsyncSession) -> CatalogService:
    return CatalogService(catalog=CatalogRepository(session))


def build_availability_service(session: AsyncSession, settings: Settings) -> AvailabilityService:
    return AvailabilityService(
        uow=session,
        catalog=CatalogRepository(session),
        availability=AvailabilityRepository(session),
        limiter=build_rate_limiter(session),
        policy=AvailabilityPolicy.from_settings(settings),
    )


def build_quote_service(session: AsyncSession, settings: Settings) -> QuoteService:
    inbox = settings.business_inbox_email.strip()
    return QuoteService(
        uow=session,
        quotes=QuoteRepository(session),
        availability=build_availability_service(session, settings),
        customers=CustomerRepository(session),
        outbox=OutboxRepository(session),
        notifications=QuoteNotificationConfig(
            business_inbox=[inbox] if inbox else [], timezone=settings.business_timezone
        ),
    )


def build_admin_overview_service(
    read_sessions: async_sessionmaker[AsyncSession],
) -> AdminOverviewService:
    """Takes a session factory, not a session: its reads run concurrently, each in its own."""
    return AdminOverviewService(reads=OverviewRepository(read_sessions))


def build_quote_admin_service(session: AsyncSession) -> QuoteAdminService:
    return QuoteAdminService(
        uow=session, quotes=QuoteRepository(session), outbox=OutboxRepository(session)
    )


def build_email_sender(settings: Settings) -> EmailSender:
    """One sender per worker process, chosen by settings.email_provider."""
    if settings.email_provider == "fake":
        if settings.is_prod:
            raise RuntimeError(
                "EMAIL_PROVIDER=fake is not allowed in prod: emails would be marked sent "
                "without being sent. Configure a real provider."
            )
        return FakeEmailSender()
    if settings.email_provider == "smtp":
        if not settings.smtp_host:
            raise RuntimeError("EMAIL_PROVIDER=smtp needs SMTP_HOST.")
        return SmtpEmailSender(
            host=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_username,
            password=settings.smtp_password.get_secret_value(),
            sender=settings.email_from,
            security=settings.smtp_security,
            timeout_seconds=settings.email_send_timeout_seconds,
        )
    raise RuntimeError(f"Unknown EMAIL_PROVIDER: {settings.email_provider}")


def build_outbox_dispatcher(
    session: AsyncSession, settings: Settings, email: EmailSender
) -> OutboxDispatcher:
    return OutboxDispatcher(
        uow=session,
        outbox=OutboxRepository(session),
        email=email,
        policy=OutboxPolicy.from_settings(settings),
    )
