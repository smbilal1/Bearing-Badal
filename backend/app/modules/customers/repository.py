import uuid
from datetime import datetime

from sqlalchemy import ColumnElement, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError
from app.db.like import contains_pattern
from app.modules.customers.access import AccessStatus, access_status_clause
from app.modules.customers.models import Customer, CustomerPhone, PendingSignup

EMAIL_TAKEN = "An account with this email already exists."


class CustomerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, customer_id: uuid.UUID) -> Customer | None:
        return await self.session.get(Customer, customer_id)

    async def get_by_email(self, email: str) -> Customer | None:
        """Case-insensitive (citext)."""
        stmt = select(Customer).where(Customer.email == email)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def add(self, customer: Customer) -> None:
        try:
            async with self.session.begin_nested():
                self.session.add(customer)
        except IntegrityError as exc:
            raise ConflictError(EMAIL_TAKEN, code="email_taken") from exc

    async def flush_email_change(self) -> None:
        """Flush an email change so the unique constraint is checked here, not at commit."""
        try:
            async with self.session.begin_nested():
                await self.session.flush()
        except IntegrityError as exc:
            raise ConflictError(EMAIL_TAKEN, code="email_taken") from exc

    async def search(
        self,
        *,
        q: str | None,
        status: AccessStatus | None,
        now: datetime,
        offset: int,
        limit: int,
    ) -> tuple[list[Customer], int]:
        conditions: list[ColumnElement[bool]] = []
        if q:
            pattern = contains_pattern(q.strip())
            conditions.append(
                or_(
                    Customer.email.ilike(pattern),
                    Customer.company_name.ilike(pattern),
                    Customer.contact_name.ilike(pattern),
                    Customer.phone_e164.ilike(pattern),
                )
            )
        if status is not None:
            conditions.append(access_status_clause(status, now))

        total = (
            await self.session.execute(
                select(func.count()).select_from(Customer).where(*conditions)
            )
        ).scalar_one()
        stmt = (
            select(Customer)
            .where(*conditions)
            .order_by(Customer.created_at.desc(), Customer.id.desc())
            .offset(offset)
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars()), total


class PendingSignupRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_email(self, email: str) -> PendingSignup | None:
        stmt = select(PendingSignup).where(PendingSignup.email == email)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def add(self, pending: PendingSignup) -> bool:
        """False if a concurrent sign-up for the same email was stored first."""
        try:
            async with self.session.begin_nested():
                self.session.add(pending)
                await self.session.flush()
        except IntegrityError:
            return False
        return True

    async def delete(self, pending: PendingSignup) -> None:
        await self.session.delete(pending)

    async def purge_expired(self, before: datetime) -> int:
        """Sign-ups whose code expired before `before` and were never verified."""
        result = await self.session.execute(
            delete(PendingSignup).where(PendingSignup.code_expires_at < before)
        )
        return int(getattr(result, "rowcount", 0) or 0)


class CustomerPhoneRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_for_customer(self, customer_id: uuid.UUID) -> list[CustomerPhone]:
        stmt = (
            select(CustomerPhone)
            .where(CustomerPhone.customer_id == customer_id)
            .order_by(CustomerPhone.created_at)
        )
        return list((await self.session.execute(stmt)).scalars())

    async def get(self, customer_id: uuid.UUID, phone_id: uuid.UUID) -> CustomerPhone | None:
        stmt = select(CustomerPhone).where(
            CustomerPhone.id == phone_id, CustomerPhone.customer_id == customer_id
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def add(self, phone: CustomerPhone) -> None:
        try:
            async with self.session.begin_nested():
                self.session.add(phone)
        except IntegrityError as exc:
            raise ConflictError(
                "This WhatsApp number is already assigned to an active customer.",
                code="phone_in_use",
            ) from exc
