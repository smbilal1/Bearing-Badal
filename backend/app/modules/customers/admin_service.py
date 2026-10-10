"""Customer management for admins (FR-ADM-4, FR-AUTH-1, FR-AUTH-2, FR-AUTH-4)."""

import re
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta

from uuid_utils.compat import uuid7

from app.core.clock import Clock, utcnow
from app.core.exceptions import InvalidInputError, NotFoundError
from app.core.uow import UnitOfWork
from app.modules.auth.passwords import PasswordHasher
from app.modules.auth.repository import AuthSessionRepository
from app.modules.auth.tokens import new_setup_code, normalize_setup_code
from app.modules.customers.models import Customer, CustomerPhone
from app.modules.customers.repository import CustomerPhoneRepository, CustomerRepository

USERNAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]{2,63}$")
E164_PATTERN = re.compile(r"^\+[1-9][0-9]{7,14}$")
UPDATABLE_FIELDS = frozenset({"company_name", "contact_name", "email", "notes"})
MAX_PAGE_SIZE = 100


@dataclass(frozen=True)
class SetupCode:
    """Shown to the admin exactly once; only its hash is stored."""

    code: str
    expires_at: datetime


def normalize_username(username: str) -> str:
    value = username.strip().lower()
    if not USERNAME_PATTERN.match(value):
        raise InvalidInputError(
            "Username must be 3-64 characters: letters, digits, '.', '_' or '-'.",
            code="invalid_username",
        )
    return value


def normalize_phone(raw: str) -> str:
    """'+92 300-1234567', '0092 300 1234567' -> '+923001234567'."""
    value = re.sub(r"[\s\-().]", "", raw)
    if value.startswith("00"):
        value = "+" + value[2:]
    if not E164_PATTERN.match(value):
        raise InvalidInputError(
            "Phone number must be in international format, e.g. +923001234567.",
            code="invalid_phone",
        )
    return value


class CustomerAdminService:
    def __init__(
        self,
        *,
        uow: UnitOfWork,
        customers: CustomerRepository,
        phones: CustomerPhoneRepository,
        sessions: AuthSessionRepository,
        passwords: PasswordHasher,
        setup_code_ttl: timedelta,
        clock: Clock = utcnow,
    ) -> None:
        self.uow = uow
        self.customers = customers
        self.phones = phones
        self.sessions = sessions
        self.passwords = passwords
        self.setup_code_ttl = setup_code_ttl
        self.clock = clock

    async def create(
        self,
        *,
        username: str,
        company_name: str,
        contact_name: str | None = None,
        email: str | None = None,
        notes: str | None = None,
        created_by: uuid.UUID | None = None,
    ) -> tuple[Customer, SetupCode]:
        now = self.clock()
        customer = Customer(
            id=uuid7(),
            username=normalize_username(username),
            company_name=company_name.strip(),
            contact_name=contact_name,
            email=email,
            notes=notes,
            is_active=True,
            created_by=created_by,
            created_at=now,
            updated_at=now,
        )
        setup_code = await self._issue_setup_code(customer)
        await self.customers.add(customer)
        await self.uow.commit()
        return customer, setup_code

    async def search(
        self,
        *,
        q: str | None = None,
        is_active: bool | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[Customer], int]:
        return await self.customers.search(
            q=q, is_active=is_active, offset=max(offset, 0), limit=min(max(limit, 1), MAX_PAGE_SIZE)
        )

    async def get(self, customer_id: uuid.UUID) -> Customer:
        customer = await self.customers.get(customer_id)
        if customer is None:
            raise NotFoundError("Customer not found.")
        return customer

    async def update(self, customer_id: uuid.UUID, changes: Mapping[str, object]) -> Customer:
        unknown = set(changes) - UPDATABLE_FIELDS
        if unknown:
            raise InvalidInputError(f"Cannot update: {', '.join(sorted(unknown))}.")
        if "company_name" in changes and not str(changes["company_name"] or "").strip():
            raise InvalidInputError("Company name is required.", code="invalid_company_name")
        customer = await self.get(customer_id)
        for field, value in changes.items():
            setattr(customer, field, value)
        customer.updated_at = self.clock()
        await self.uow.commit()
        return customer

    async def deactivate(self, customer_id: uuid.UUID) -> Customer:
        """Blocks the app and WhatsApp from the next request (FR-AUTH-2)."""
        customer = await self.get(customer_id)
        now = self.clock()
        if customer.is_active:
            customer.is_active = False
            customer.deactivated_at = now
            customer.updated_at = now
        await self.sessions.revoke_all_for_customer(customer.id, now)
        await self.uow.commit()
        return customer

    async def activate(self, customer_id: uuid.UUID) -> Customer:
        customer = await self.get(customer_id)
        if not customer.is_active:
            customer.is_active = True
            customer.deactivated_at = None
            customer.updated_at = self.clock()
        await self.uow.commit()
        return customer

    async def reset_credential(self, customer_id: uuid.UUID) -> SetupCode:
        """Clears the password, signs out every device, and issues a new setup code."""
        customer = await self.get(customer_id)
        now = self.clock()
        customer.password_hash = None
        customer.updated_at = now
        setup_code = await self._issue_setup_code(customer)
        await self.sessions.revoke_all_for_customer(customer.id, now)
        await self.uow.commit()
        return setup_code

    async def revoke_sessions(self, customer_id: uuid.UUID) -> None:
        """Signs the customer out of every device (FR-AUTH-4)."""
        customer = await self.get(customer_id)
        await self.sessions.revoke_all_for_customer(customer.id, self.clock())
        await self.uow.commit()

    async def list_phones(self, customer_id: uuid.UUID) -> list[CustomerPhone]:
        customer = await self.get(customer_id)
        return await self.phones.list_for_customer(customer.id)

    async def add_phone(self, customer_id: uuid.UUID, phone: str) -> CustomerPhone:
        customer = await self.get(customer_id)
        record = CustomerPhone(
            id=uuid7(),
            customer_id=customer.id,
            phone_e164=normalize_phone(phone),
            is_active=True,
            created_at=self.clock(),
        )
        await self.phones.add(record)
        await self.uow.commit()
        return record

    async def deactivate_phone(self, customer_id: uuid.UUID, phone_id: uuid.UUID) -> CustomerPhone:
        record = await self.phones.get(customer_id, phone_id)
        if record is None:
            raise NotFoundError("Phone number not found.")
        record.is_active = False
        await self.uow.commit()
        return record

    async def _issue_setup_code(self, customer: Customer) -> SetupCode:
        code = new_setup_code()
        expires_at = self.clock() + self.setup_code_ttl
        customer.setup_code_hash = await self.passwords.hash(normalize_setup_code(code))
        customer.setup_code_expires_at = expires_at
        return SetupCode(code=code, expires_at=expires_at)
