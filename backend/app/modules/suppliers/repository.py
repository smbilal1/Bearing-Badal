import uuid

from sqlalchemy import Text, cast, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError
from app.db.like import contains_pattern
from app.modules.suppliers.models import Supplier, SupplierEmail


class SupplierRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, supplier_id: uuid.UUID) -> Supplier | None:
        return await self.session.get(Supplier, supplier_id)

    async def list_all(self) -> list[Supplier]:
        """Every supplier, active or not. Small table; used to resolve names in imports."""
        return list((await self.session.execute(select(Supplier))).scalars())

    async def add(self, supplier: Supplier) -> None:
        try:
            async with self.session.begin_nested():
                self.session.add(supplier)
        except IntegrityError as exc:
            raise _name_taken() from exc

    async def flush_rename(self) -> None:
        """Flush a name change so the unique constraint is checked here, not at commit."""
        try:
            async with self.session.begin_nested():
                await self.session.flush()
        except IntegrityError as exc:
            raise _name_taken() from exc

    async def search(
        self, *, q: str | None, is_active: bool | None, offset: int, limit: int
    ) -> tuple[list[Supplier], int]:
        conditions = []
        if q:
            conditions.append(cast(Supplier.name, Text).ilike(contains_pattern(q)))
        if is_active is not None:
            conditions.append(Supplier.is_active.is_(is_active))
        total = (
            await self.session.execute(
                select(func.count()).select_from(Supplier).where(*conditions)
            )
        ).scalar_one()
        stmt = (
            select(Supplier)
            .where(*conditions)
            .order_by(Supplier.name, Supplier.id)
            .offset(offset)
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars()), total


class SupplierEmailRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_for_supplier(self, supplier_id: uuid.UUID) -> list[SupplierEmail]:
        stmt = (
            select(SupplierEmail)
            .where(SupplierEmail.supplier_id == supplier_id)
            .order_by(SupplierEmail.created_at, SupplierEmail.id)
        )
        return list((await self.session.execute(stmt)).scalars())

    async def list_for_suppliers(
        self, supplier_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, list[SupplierEmail]]:
        result: dict[uuid.UUID, list[SupplierEmail]] = {sid: [] for sid in supplier_ids}
        if not supplier_ids:
            return result
        stmt = (
            select(SupplierEmail)
            .where(SupplierEmail.supplier_id.in_(supplier_ids))
            .order_by(SupplierEmail.created_at, SupplierEmail.id)
        )
        for email in (await self.session.execute(stmt)).scalars():
            result[email.supplier_id].append(email)
        return result

    async def get(self, supplier_id: uuid.UUID, email_id: uuid.UUID) -> SupplierEmail | None:
        stmt = select(SupplierEmail).where(
            SupplierEmail.id == email_id, SupplierEmail.supplier_id == supplier_id
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def add(self, email: SupplierEmail) -> None:
        try:
            async with self.session.begin_nested():
                self.session.add(email)
        except IntegrityError as exc:
            raise ConflictError(
                "This supplier already has this email address.", code="supplier_email_exists"
            ) from exc


def _name_taken() -> ConflictError:
    return ConflictError("A supplier with this name already exists.", code="supplier_name_taken")
