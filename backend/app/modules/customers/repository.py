import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError
from app.db.like import contains_pattern
from app.modules.customers.models import Customer, CustomerPhone


class CustomerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, customer_id: uuid.UUID) -> Customer | None:
        return await self.session.get(Customer, customer_id)

    async def get_by_username(self, username: str) -> Customer | None:
        """Case-insensitive (citext)."""
        stmt = select(Customer).where(Customer.username == username)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def add(self, customer: Customer) -> None:
        try:
            async with self.session.begin_nested():
                self.session.add(customer)
        except IntegrityError as exc:
            raise ConflictError("This username is already taken.", code="username_taken") from exc

    async def search(
        self, *, q: str | None, is_active: bool | None, offset: int, limit: int
    ) -> tuple[list[Customer], int]:
        conditions = []
        if q:
            pattern = contains_pattern(q.strip())
            conditions.append(
                or_(
                    Customer.username.ilike(pattern),
                    Customer.company_name.ilike(pattern),
                    Customer.contact_name.ilike(pattern),
                )
            )
        if is_active is not None:
            conditions.append(Customer.is_active.is_(is_active))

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
