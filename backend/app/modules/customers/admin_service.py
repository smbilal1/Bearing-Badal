"""Customer management for admins (FR-ADM-4, FR-AUTH-1, FR-AUTH-2, FR-AUTH-4), including
approving self-signed-up customers."""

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
from app.modules.customers.access import AccessStatus, access_status
from app.modules.customers.models import Customer, CustomerPhone
from app.modules.customers.repository import CustomerPhoneRepository, CustomerRepository

E164_PATTERN = re.compile(r"^\+[1-9][0-9]{7,14}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
UPDATABLE_FIELDS = frozenset({"email", "phone", "company_name", "contact_name", "notes"})
MAX_PAGE_SIZE = 100


@dataclass(frozen=True)
class SetupCode:
    """Shown to the admin exactly once; only its hash is stored."""

    code: str
    expires_at: datetime


def normalize_customer_email(email: object) -> str:
    """The login: trimmed and lower-cased (the column is case-insensitive anyway)."""
    value = str(email or "").strip().lower()
    if len(value) > 254 or not EMAIL_PATTERN.match(value):
        raise InvalidInputError("Enter a valid email address.", code="invalid_email")
    return value


def _optional(value: object) -> str | None:
    text = " ".join(str(value).split()) if value is not None else ""
    return text or None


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
        email: str,
        company_name: str | None = None,
        contact_name: str | None = None,
        phone: str | None = None,
        notes: str | None = None,
        created_by: uuid.UUID | None = None,
    ) -> tuple[Customer, SetupCode]:
        """An admin-created customer is approved at once (no trial) and gets a one-time setup
        code to choose a password."""
        now = self.clock()
        customer = Customer(
            id=uuid7(),
            email=normalize_customer_email(email),
            phone_e164=normalize_phone(phone) if phone else None,
            company_name=_optional(company_name),
            contact_name=_optional(contact_name),
            notes=notes,
            is_active=True,
            approved_at=now,
            approved_by=created_by,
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
        status: AccessStatus | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[Customer], int]:
        return await self.customers.search(
            q=q,
            status=status,
            now=self.clock(),
            offset=max(offset, 0),
            limit=min(max(limit, 1), MAX_PAGE_SIZE),
        )

    def access_status(self, customer: Customer) -> AccessStatus:
        return access_status(customer, self.clock())

    async def approve(self, customer_id: uuid.UUID, admin_id: uuid.UUID) -> Customer:
        """Full access from now on, also after the trial. A deactivated customer stays blocked
        until activated: deactivation always wins."""
        customer = await self.get(customer_id)
        if customer.approved_at is None:
            now = self.clock()
            customer.approved_at = now
            customer.approved_by = admin_id
            customer.updated_at = now
        await self.uow.commit()
        return customer

    async def get(self, customer_id: uuid.UUID) -> Customer:
        customer = await self.customers.get(customer_id)
        if customer is None:
            raise NotFoundError("Customer not found.")
        return customer

    async def update(self, customer_id: uuid.UUID, changes: Mapping[str, object]) -> Customer:
        unknown = set(changes) - UPDATABLE_FIELDS
        if unknown:
            raise InvalidInputError(f"Cannot update: {', '.join(sorted(unknown))}.")
        customer = await self.get(customer_id)
        if "email" in changes:
            customer.email = normalize_customer_email(changes["email"])
        if "phone" in changes:
            phone = changes["phone"]
            customer.phone_e164 = normalize_phone(str(phone)) if phone else None
        for field in ("company_name", "contact_name"):
            if field in changes:
                setattr(customer, field, _optional(changes[field]))
        if "notes" in changes:
            customer.notes = str(changes["notes"]) if changes["notes"] is not None else None
        customer.updated_at = self.clock()
        if "email" in changes:
            await self.customers.flush_email_change()  # 409 if another customer has it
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
