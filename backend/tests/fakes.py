"""In-memory fakes of repositories, for service and router tests (ARCHITECTURE.md §7).

They subclass the real repositories so services accept them unchanged, and mirror the
database rules the services rely on (case-insensitive unique emails, unique active phones,
the customer access rule in the session lookup). Postgres-only behaviour is covered by
tests/integration.
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.exceptions import ConflictError
from app.integrations.email.fake import FakeEmailSender
from app.modules.app_config.repository import AppSettingRepository
from app.modules.app_config.service import AppConfigService
from app.modules.auth.admin_reset import AdminPasswordResetService, AdminResetPolicy
from app.modules.auth.admin_service import AdminAccountService
from app.modules.auth.models import Admin, AdminPasswordReset, AuthSession
from app.modules.auth.passwords import PasswordHasher
from app.modules.auth.repository import (
    AdminPasswordResetRepository,
    AdminRepository,
    AuthSessionRepository,
)
from app.modules.auth.service import AuthPolicy, AuthService
from app.modules.auth.signup import SignupPolicy, SignupService
from app.modules.auth.tokens import TokenHasher
from app.modules.availability.service import AvailabilityPolicy, AvailabilityService
from app.modules.catalog.admin_repository import OptionAdminRow
from app.modules.catalog.admin_service import CatalogAdminService
from app.modules.catalog.import_service import CatalogImportService
from app.modules.catalog.models import Brand
from app.modules.catalog.service import CatalogService
from app.modules.customers.access import AccessStatus, access_status, has_access
from app.modules.customers.admin_service import CustomerAdminService
from app.modules.customers.models import Customer, CustomerPhone, PendingSignup
from app.modules.customers.repository import (
    EMAIL_TAKEN,
    CustomerPhoneRepository,
    CustomerRepository,
    PendingSignupRepository,
)
from app.modules.customers.service import CustomerService
from app.modules.notifications.service import OutboxDispatcher, OutboxPolicy
from app.modules.quotes.admin_service import QuoteAdminService
from app.modules.quotes.service import QuoteNotificationConfig, QuoteService
from app.modules.rate_limit.repository import RateLimitRepository
from app.modules.rate_limit.service import RateLimiter
from app.modules.suppliers.admin_service import NewSupplierEmail, SupplierAdminService
from app.modules.suppliers.models import Supplier
from tests.catalog_fakes import (
    CatalogStore,
    FakeCatalogAdminRepository,
    FakeCatalogRepository,
    FakeSupplierEmailRepository,
    FakeSupplierRepository,
)
from tests.quote_fakes import (
    FakeAvailabilityRepository,
    FakeOutboxRepository,
    FakeQuoteRepository,
    QuoteStore,
)

# Cheap argon2 parameters: same code path, milliseconds instead of ~50 ms per hash.
FAST_PASSWORDS = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)

TEST_POLICY = AuthPolicy(
    access_ttl=timedelta(minutes=15),
    customer_refresh_ttl=timedelta(days=90),
    admin_refresh_ttl=timedelta(hours=12),
    refresh_reuse_grace=timedelta(seconds=30),
    max_failures_per_user=3,
    max_failures_per_ip=10,
    lockout_window=timedelta(minutes=15),
    setup_code_ttl=timedelta(days=7),
)


TEST_AVAILABILITY = AvailabilityPolicy(
    max_quantity=100_000, checks_per_option_per_day=6, checks_per_day=20
)
TEST_OUTBOX = OutboxPolicy(
    batch_size=10,
    lease=timedelta(minutes=5),
    max_attempts=3,
    retry_base=timedelta(seconds=30),
    send_timeout_seconds=5,
)
BUSINESS_INBOX = "sales@example.com"
TEST_SIGNUP = SignupPolicy(
    trial=timedelta(days=7),
    code_ttl=timedelta(minutes=10),
    max_attempts=5,
    resend_cooldown=timedelta(seconds=60),
    codes_per_email_per_hour=5,
    signups_per_ip_per_hour=20,
)


class Clock:
    def __init__(self, start: datetime | None = None) -> None:
        self.now = start or datetime(2026, 10, 1, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


class FakeUow:
    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        pass


class FakeRateLimitStore(RateLimitRepository):
    def __init__(self) -> None:
        self.counts: dict[tuple[str, datetime], int] = {}

    async def increment(self, key: str, window_start: datetime, expires_at: datetime) -> int:
        self.counts[(key, window_start)] = self.counts.get((key, window_start), 0) + 1
        return self.counts[(key, window_start)]

    async def count(self, key: str, window_start: datetime) -> int:
        return self.counts.get((key, window_start), 0)

    async def reset(self, key: str) -> None:
        self.counts = {k: v for k, v in self.counts.items() if k[0] != key}


class FakeCustomerRepository(CustomerRepository):
    def __init__(self) -> None:
        self.rows: dict[uuid.UUID, Customer] = {}

    async def get(self, customer_id: uuid.UUID) -> Customer | None:
        return self.rows.get(customer_id)

    async def get_by_email(self, email: str) -> Customer | None:
        return next((c for c in self.rows.values() if c.email.lower() == email.lower()), None)

    def _check_unique_emails(self, rows: list[Customer]) -> None:
        emails = [c.email.lower() for c in rows]
        if len(emails) != len(set(emails)):
            raise ConflictError(EMAIL_TAKEN, code="email_taken")

    async def add(self, customer: Customer) -> None:
        self._check_unique_emails([*self.rows.values(), customer])
        self.rows[customer.id] = customer

    async def flush_email_change(self) -> None:
        self._check_unique_emails(list(self.rows.values()))

    async def search(
        self,
        *,
        q: str | None,
        status: AccessStatus | None,
        now: datetime,
        offset: int,
        limit: int,
    ) -> tuple[list[Customer], int]:
        def text(c: Customer) -> str:
            parts = [c.email, c.company_name, c.contact_name, c.phone_e164]
            return " ".join(p for p in parts if p)

        items = sorted(
            (
                c
                for c in self.rows.values()
                if (status is None or access_status(c, now) == status)
                and (not q or q.lower() in text(c).lower())
            ),
            key=lambda c: (c.created_at, c.id),
            reverse=True,
        )
        return items[offset : offset + limit], len(items)


class FakePendingSignupRepository(PendingSignupRepository):
    def __init__(self) -> None:
        self.rows: dict[str, PendingSignup] = {}  # by lower-cased email

    async def get_by_email(self, email: str) -> PendingSignup | None:
        return self.rows.get(email.lower())

    async def add(self, pending: PendingSignup) -> bool:
        if pending.email.lower() in self.rows:
            return False
        self.rows[pending.email.lower()] = pending
        return True

    async def delete(self, pending: PendingSignup) -> None:
        self.rows.pop(pending.email.lower(), None)

    async def purge_expired(self, before: datetime) -> int:
        expired = [k for k, p in self.rows.items() if p.code_expires_at < before]
        for key in expired:
            del self.rows[key]
        return len(expired)


class FakeCustomerPhoneRepository(CustomerPhoneRepository):
    def __init__(self) -> None:
        self.rows: dict[uuid.UUID, CustomerPhone] = {}

    async def list_for_customer(self, customer_id: uuid.UUID) -> list[CustomerPhone]:
        return [p for p in self.rows.values() if p.customer_id == customer_id]

    async def get(self, customer_id: uuid.UUID, phone_id: uuid.UUID) -> CustomerPhone | None:
        phone = self.rows.get(phone_id)
        return phone if phone and phone.customer_id == customer_id else None

    async def add(self, phone: CustomerPhone) -> None:
        if any(p.is_active and p.phone_e164 == phone.phone_e164 for p in self.rows.values()):
            raise ConflictError("Number already assigned.", code="phone_in_use")
        self.rows[phone.id] = phone


class FakeAdminRepository(AdminRepository):
    def __init__(self) -> None:
        self.rows: dict[uuid.UUID, Admin] = {}

    async def get(self, admin_id: uuid.UUID) -> Admin | None:
        return self.rows.get(admin_id)

    async def get_by_email(self, email: str) -> Admin | None:
        return next((a for a in self.rows.values() if a.email.lower() == email.lower()), None)

    async def add(self, admin: Admin) -> None:
        if await self.get_by_email(admin.email):
            raise ConflictError("Email taken.", code="email_taken")
        self.rows[admin.id] = admin


class FakeAuthSessionRepository(AuthSessionRepository):
    def __init__(self, customers: FakeCustomerRepository, admins: FakeAdminRepository) -> None:
        self.rows: dict[uuid.UUID, AuthSession] = {}
        self.customers = customers
        self.admins = admins

    async def add(self, auth_session: AuthSession) -> None:
        self.rows[auth_session.id] = auth_session

    def _live(self, access_token_hash: str, now: datetime) -> AuthSession | None:
        return next(
            (
                s
                for s in self.rows.values()
                if s.access_token_hash == access_token_hash
                and s.revoked_at is None
                and s.access_expires_at > now
            ),
            None,
        )

    async def find_customer_session(
        self, access_token_hash: str, now: datetime
    ) -> tuple[AuthSession, Customer] | None:
        s = self._live(access_token_hash, now)
        customer = self.customers.rows.get(s.customer_id) if s and s.customer_id else None
        # Same rule as the SQL: active, and approved or still in the trial.
        return (s, customer) if s and customer and has_access(customer, now) else None

    async def find_admin_session(
        self, access_token_hash: str, now: datetime
    ) -> tuple[AuthSession, Admin] | None:
        s = self._live(access_token_hash, now)
        admin = self.admins.rows.get(s.admin_id) if s and s.admin_id else None
        return (s, admin) if s and admin and admin.is_active else None

    async def get_by_refresh_hash_for_update(self, refresh_token_hash: str) -> AuthSession | None:
        return next(
            (s for s in self.rows.values() if s.refresh_token_hash == refresh_token_hash), None
        )

    async def revoke_family(self, family_id: uuid.UUID, now: datetime) -> None:
        for s in self.rows.values():
            if s.family_id == family_id and s.revoked_at is None:
                s.revoked_at = now

    async def revoke_all_for_customer(self, customer_id: uuid.UUID, now: datetime) -> None:
        for s in self.rows.values():
            if s.customer_id == customer_id and s.revoked_at is None:
                s.revoked_at = now

    async def revoke_all_for_admin(
        self, admin_id: uuid.UUID, now: datetime, *, keep_family_id: uuid.UUID | None = None
    ) -> None:
        for s in self.rows.values():
            if s.admin_id == admin_id and s.revoked_at is None and s.family_id != keep_family_id:
                s.revoked_at = now


class FakeAdminPasswordResetRepository(AdminPasswordResetRepository):
    def __init__(self) -> None:
        self.rows: dict[uuid.UUID, AdminPasswordReset] = {}

    async def add(self, reset: AdminPasswordReset) -> None:
        self.rows[reset.id] = reset

    async def get_by_token_hash_for_update(self, token_hash: str) -> AdminPasswordReset | None:
        return next((r for r in self.rows.values() if r.token_hash == token_hash), None)

    async def close_open_for_admin(self, admin_id: uuid.UUID, now: datetime) -> None:
        for r in self.rows.values():
            if r.admin_id == admin_id and r.used_at is None:
                r.used_at = now

    async def purge_expired(self, before: datetime) -> int:
        expired = [k for k, r in self.rows.items() if r.expires_at < before]
        for key in expired:
            del self.rows[key]
        return len(expired)


class FakeAppSettingRepository(AppSettingRepository):
    def __init__(self) -> None:
        self.values: dict[str, Any] = {}

    async def get_value(self, key: str) -> Any | None:
        return self.values.get(key)

    async def set_value(self, key: str, value: Any) -> None:
        self.values[key] = value


@dataclass
class World:
    """One consistent in-memory 'database' shared by all services in a test."""

    clock: Clock = field(default_factory=Clock)
    uow: FakeUow = field(default_factory=FakeUow)
    customers: FakeCustomerRepository = field(default_factory=FakeCustomerRepository)
    phones: FakeCustomerPhoneRepository = field(default_factory=FakeCustomerPhoneRepository)
    admins: FakeAdminRepository = field(default_factory=FakeAdminRepository)
    rate_limits: FakeRateLimitStore = field(default_factory=FakeRateLimitStore)
    app_settings: FakeAppSettingRepository = field(default_factory=FakeAppSettingRepository)
    catalog: CatalogStore = field(default_factory=CatalogStore)
    pending_signups: FakePendingSignupRepository = field(
        default_factory=FakePendingSignupRepository
    )
    signup_policy: SignupPolicy = TEST_SIGNUP
    quotes: QuoteStore = field(default_factory=QuoteStore)
    email: FakeEmailSender = field(default_factory=FakeEmailSender)
    availability_policy: AvailabilityPolicy = TEST_AVAILABILITY
    outbox_policy: OutboxPolicy = TEST_OUTBOX
    business_inbox: list[str] = field(default_factory=lambda: [BUSINESS_INBOX])
    policy: AuthPolicy = TEST_POLICY
    tokens: TokenHasher = field(default_factory=lambda: TokenHasher("test-pepper"))
    sessions: FakeAuthSessionRepository = field(init=False)
    admin_resets: FakeAdminPasswordResetRepository = field(
        default_factory=FakeAdminPasswordResetRepository
    )
    admin_reset_policy: AdminResetPolicy = field(
        default_factory=lambda: AdminResetPolicy(
            portal_url="https://admin.example.com",
            link_ttl=timedelta(minutes=30),
            per_email_per_hour=3,
            per_ip_per_hour=10,
        )
    )

    def __post_init__(self) -> None:
        self.sessions = FakeAuthSessionRepository(self.customers, self.admins)

    def auth_service(self) -> AuthService:
        return AuthService(
            uow=self.uow,
            customers=self.customers,
            admins=self.admins,
            sessions=self.sessions,
            limiter=RateLimiter(self.rate_limits, clock=self.clock),
            passwords=FAST_PASSWORDS,
            tokens=self.tokens,
            policy=self.policy,
            clock=self.clock,
        )

    def customer_admin_service(self) -> CustomerAdminService:
        return CustomerAdminService(
            uow=self.uow,
            customers=self.customers,
            phones=self.phones,
            sessions=self.sessions,
            passwords=FAST_PASSWORDS,
            setup_code_ttl=self.policy.setup_code_ttl,
            clock=self.clock,
        )

    def customer_service(self) -> CustomerService:
        return CustomerService(customers=self.customers, clock=self.clock)

    def signup_service(self) -> SignupService:
        return SignupService(
            uow=self.uow,
            customers=self.customers,
            pending=self.pending_signups,
            outbox=FakeOutboxRepository(self.quotes),
            limiter=RateLimiter(self.rate_limits, clock=self.clock),
            passwords=FAST_PASSWORDS,
            tokens=self.tokens,
            auth=self.auth_service(),
            policy=self.signup_policy,
            clock=self.clock,
        )

    def admin_password_reset_service(self) -> AdminPasswordResetService:
        return AdminPasswordResetService(
            uow=self.uow,
            admins=self.admins,
            resets=self.admin_resets,
            sessions=self.sessions,
            outbox=FakeOutboxRepository(self.quotes),
            limiter=RateLimiter(self.rate_limits, clock=self.clock),
            passwords=FAST_PASSWORDS,
            tokens=self.tokens,
            policy=self.admin_reset_policy,
            clock=self.clock,
        )

    def last_admin_reset_link(self, email: str) -> str:
        """The link from the newest reset email to this address, as the admin clicks it."""
        messages = [
            m
            for m in self.quotes.outbox.values()
            if m.kind == "admin_password_reset" and m.payload["to"] == [email.lower()]
        ]
        newest = max(messages, key=lambda m: m.created_at)
        body = str(newest.payload["body_text"])
        return next(word for word in body.split() if word.startswith("https://"))

    def admin_account_service(self) -> AdminAccountService:
        return AdminAccountService(
            uow=self.uow, admins=self.admins, passwords=FAST_PASSWORDS, clock=self.clock
        )

    def app_config_service(self) -> AppConfigService:
        return AppConfigService(uow=self.uow, settings=self.app_settings)

    def supplier_admin_service(self) -> SupplierAdminService:
        return SupplierAdminService(
            uow=self.uow,
            suppliers=FakeSupplierRepository(self.catalog),
            emails=FakeSupplierEmailRepository(self.catalog),
            clock=self.clock,
        )

    def catalog_admin_service(self) -> CatalogAdminService:
        return CatalogAdminService(
            uow=self.uow,
            catalog=FakeCatalogRepository(self.catalog),
            admin=FakeCatalogAdminRepository(self.catalog),
            suppliers=FakeSupplierRepository(self.catalog),
            clock=self.clock,
        )

    def catalog_import_service(self) -> CatalogImportService:
        return CatalogImportService(
            uow=self.uow,
            admin=FakeCatalogAdminRepository(self.catalog),
            suppliers=FakeSupplierRepository(self.catalog),
            clock=self.clock,
        )

    def catalog_service(self) -> CatalogService:
        return CatalogService(catalog=FakeCatalogRepository(self.catalog))

    def availability_service(self) -> AvailabilityService:
        return AvailabilityService(
            uow=self.uow,
            catalog=FakeCatalogRepository(self.catalog),
            availability=FakeAvailabilityRepository(self.catalog, self.quotes),
            limiter=RateLimiter(self.rate_limits, clock=self.clock),
            policy=self.availability_policy,
            clock=self.clock,
        )

    def quote_service(self) -> QuoteService:
        return QuoteService(
            uow=self.uow,
            quotes=FakeQuoteRepository(self.quotes, self.customers.rows),
            availability=self.availability_service(),
            customers=self.customers,
            outbox=FakeOutboxRepository(self.quotes),
            notifications=QuoteNotificationConfig(
                business_inbox=self.business_inbox, timezone="Asia/Karachi"
            ),
            clock=self.clock,
        )

    def quote_admin_service(self) -> QuoteAdminService:
        return QuoteAdminService(
            uow=self.uow,
            quotes=FakeQuoteRepository(self.quotes, self.customers.rows),
            outbox=FakeOutboxRepository(self.quotes),
            clock=self.clock,
        )

    def outbox_dispatcher(self) -> OutboxDispatcher:
        return OutboxDispatcher(
            uow=self.uow,
            outbox=FakeOutboxRepository(self.quotes),
            email=self.email,
            policy=self.outbox_policy,
            clock=self.clock,
        )

    async def option(
        self,
        *,
        stock: int = 25,
        number: str = "6205-2RS",
        brand: str = "SKF",
        supplier: str = "Karachi Bearing House",
        supplier_emails: tuple[str, ...] = ("sales@kbh.example",),
        type: str | None = "2RS",
        city: str | None = None,
    ) -> OptionAdminRow:
        """An active option with its bearing, brand and supplier, reusing those by name."""
        catalog = self.catalog_admin_service()
        brand_row = next(
            (b for b in self.catalog.brands.values() if b.name == brand), None
        ) or await catalog.create_brand(brand)
        supplier_row = next(
            (s for s in self.catalog.suppliers.values() if s.name == supplier), None
        )
        if supplier_row is None:
            supplier_row, _ = await self.supplier_admin_service().create(
                name=supplier, emails=[NewSupplierEmail(email=e) for e in supplier_emails]
            )
        bearing = next(
            (b for b in self.catalog.bearings.values() if b.number == number), None
        ) or await catalog.create_bearing(number)
        return await catalog.create_option(
            bearing_id=bearing.id,
            brand_id=brand_row.id,
            supplier_id=supplier_row.id,
            type=type,
            city=city,
            qty=stock,
        )

    async def brand(self, name: str = "SKF") -> Brand:
        return await self.catalog_admin_service().create_brand(name)

    async def supplier(self, name: str = "Karachi Bearing House") -> Supplier:
        supplier, _ = await self.supplier_admin_service().create(name=name)
        return supplier

    async def active_customer(
        self,
        email: str = "acme@example.com",
        password: str = "correct horse battery",
        company_name: str | None = "Acme Traders",
        phone: str | None = None,
    ) -> Customer:
        """An admin-created (so approved) customer who has completed first login."""
        customer, setup = await self.customer_admin_service().create(
            email=email, company_name=company_name, phone=phone
        )
        await self.auth_service().set_customer_password(
            email, setup.code, password, client_ip="10.0.0.1"
        )
        return customer

    def last_signup_code(self, email: str) -> str:
        """The code from the newest sign-up email to this address, as the user reads it."""
        messages = [
            m
            for m in self.quotes.outbox.values()
            if m.kind == "signup_code" and m.payload["to"] == [email.lower()]
        ]
        newest = max(messages, key=lambda m: m.created_at)
        return str(newest.payload["subject"]).rsplit(" ", 1)[-1]

    async def signed_up_customer(
        self, email: str = "new@company.com", password: str = "trial password 1"
    ) -> Customer:
        """A self-signed-up customer: verified, in the trial, not approved."""
        signups = self.signup_service()
        await signups.signup(
            email=email, phone="+923001234567", password=password, client_ip="10.0.0.9"
        )
        await signups.verify(email=email, code=self.last_signup_code(email), password=password)
        customer = await self.customers.get_by_email(email)
        assert customer is not None
        return customer

    async def admin(
        self,
        email: str = "owner@example.com",
        password: str = "admin password 1",
        role: str = "admin",
    ) -> Admin:
        return await self.admin_account_service().create(
            email=email, full_name="Owner", password=password, role=role
        )
