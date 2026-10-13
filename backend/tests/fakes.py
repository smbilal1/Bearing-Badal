"""In-memory fakes of repositories, for service and router tests (ARCHITECTURE.md §7).

They subclass the real repositories so services accept them unchanged, and mirror the
database rules the services rely on (case-insensitive usernames, unique active phones, the
active-customer join). Postgres-only behaviour is covered by tests/integration.
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.exceptions import ConflictError
from app.integrations.email.fake import FakeEmailSender
from app.modules.app_config.repository import AppSettingRepository
from app.modules.app_config.service import AppConfigService
from app.modules.auth.admin_service import AdminAccountService
from app.modules.auth.models import Admin, AuthSession
from app.modules.auth.passwords import PasswordHasher
from app.modules.auth.repository import AdminRepository, AuthSessionRepository
from app.modules.auth.service import AuthPolicy, AuthService
from app.modules.auth.tokens import TokenHasher
from app.modules.availability.service import AvailabilityPolicy, AvailabilityService
from app.modules.catalog.admin_repository import OptionAdminRow
from app.modules.catalog.admin_service import CatalogAdminService
from app.modules.catalog.import_service import CatalogImportService
from app.modules.catalog.models import Brand
from app.modules.catalog.service import CatalogService
from app.modules.customers.admin_service import CustomerAdminService
from app.modules.customers.models import Customer, CustomerPhone
from app.modules.customers.repository import CustomerPhoneRepository, CustomerRepository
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

    async def get_by_username(self, username: str) -> Customer | None:
        return next((c for c in self.rows.values() if c.username.lower() == username.lower()), None)

    async def add(self, customer: Customer) -> None:
        if await self.get_by_username(customer.username):
            raise ConflictError("This username is already taken.", code="username_taken")
        self.rows[customer.id] = customer

    async def search(
        self, *, q: str | None, is_active: bool | None, offset: int, limit: int
    ) -> tuple[list[Customer], int]:
        items = [
            c
            for c in self.rows.values()
            if (is_active is None or c.is_active == is_active)
            and (not q or q.lower() in f"{c.username} {c.company_name}".lower())
        ]
        return items[offset : offset + limit], len(items)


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
        return (s, customer) if s and customer and customer.is_active else None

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
    quotes: QuoteStore = field(default_factory=QuoteStore)
    email: FakeEmailSender = field(default_factory=FakeEmailSender)
    availability_policy: AvailabilityPolicy = TEST_AVAILABILITY
    outbox_policy: OutboxPolicy = TEST_OUTBOX
    business_inbox: list[str] = field(default_factory=lambda: [BUSINESS_INBOX])
    policy: AuthPolicy = TEST_POLICY
    tokens: TokenHasher = field(default_factory=lambda: TokenHasher("test-pepper"))
    sessions: FakeAuthSessionRepository = field(init=False)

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
        return CustomerService(customers=self.customers)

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
            supplier_emails=FakeSupplierEmailRepository(self.catalog),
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
            qty=stock,
        )

    async def brand(self, name: str = "SKF") -> Brand:
        return await self.catalog_admin_service().create_brand(name)

    async def supplier(self, name: str = "Karachi Bearing House") -> Supplier:
        supplier, _ = await self.supplier_admin_service().create(name=name)
        return supplier

    async def active_customer(
        self, username: str = "acme", password: str = "correct horse battery"
    ) -> Customer:
        """A customer who has completed first login and has a password."""
        customer, setup = await self.customer_admin_service().create(
            username=username, company_name="Acme Traders"
        )
        await self.auth_service().set_customer_password(
            username, setup.code, password, client_ip="10.0.0.1"
        )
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
