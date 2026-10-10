"""Supplier records and their notification addresses, for admins (FR-ADM-1, FR-ADM-3).

Suppliers are never deleted: options and quotes reference them (DATABASE.md §1, principle 3).
Deactivate instead.
"""

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from uuid_utils.compat import uuid7

from app.core.clock import Clock, utcnow
from app.core.exceptions import InvalidInputError, NotFoundError
from app.core.uow import UnitOfWork
from app.modules.suppliers.models import EMAIL_KINDS, Supplier, SupplierEmail
from app.modules.suppliers.repository import SupplierEmailRepository, SupplierRepository

UPDATABLE_FIELDS = frozenset({"name", "notes", "is_active"})
MAX_PAGE_SIZE = 100


@dataclass(frozen=True)
class NewSupplierEmail:
    email: str
    kind: str = "to"


def clean_name(name: object, what: str) -> str:
    value = " ".join(str(name or "").split())
    if not value:
        raise InvalidInputError(f"{what} name is required.", code="invalid_name")
    return value


def _check_kind(kind: str) -> str:
    if kind not in EMAIL_KINDS:
        raise InvalidInputError("Email kind must be 'to' or 'cc'.", code="invalid_email_kind")
    return kind


class SupplierAdminService:
    def __init__(
        self,
        *,
        uow: UnitOfWork,
        suppliers: SupplierRepository,
        emails: SupplierEmailRepository,
        clock: Clock = utcnow,
    ) -> None:
        self.uow = uow
        self.suppliers = suppliers
        self.emails = emails
        self.clock = clock

    async def create(
        self,
        *,
        name: str,
        notes: str | None = None,
        emails: Sequence[NewSupplierEmail] = (),
    ) -> tuple[Supplier, list[SupplierEmail]]:
        now = self.clock()
        supplier = Supplier(
            id=uuid7(),
            name=clean_name(name, "Supplier"),
            notes=notes,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        await self.suppliers.add(supplier)
        added = [await self._add_email(supplier, e.email, e.kind) for e in emails]
        await self.uow.commit()
        return supplier, added

    async def search(
        self,
        *,
        q: str | None = None,
        is_active: bool | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[Supplier], int]:
        return await self.suppliers.search(
            q=q.strip() if q else None,
            is_active=is_active,
            offset=max(offset, 0),
            limit=min(max(limit, 1), MAX_PAGE_SIZE),
        )

    async def get(self, supplier_id: uuid.UUID) -> Supplier:
        supplier = await self.suppliers.get(supplier_id)
        if supplier is None:
            raise NotFoundError("Supplier not found.")
        return supplier

    async def update(self, supplier_id: uuid.UUID, changes: Mapping[str, object]) -> Supplier:
        unknown = set(changes) - UPDATABLE_FIELDS
        if unknown:
            raise InvalidInputError(f"Cannot update: {', '.join(sorted(unknown))}.")
        if "is_active" in changes and changes["is_active"] is None:
            raise InvalidInputError("is_active cannot be null.")
        supplier = await self.get(supplier_id)
        for field, value in changes.items():
            setattr(supplier, field, clean_name(value, "Supplier") if field == "name" else value)
        supplier.updated_at = self.clock()
        if "name" in changes:
            await self.suppliers.flush_rename()
        await self.uow.commit()
        return supplier

    async def list_emails(self, supplier_id: uuid.UUID) -> list[SupplierEmail]:
        supplier = await self.get(supplier_id)
        return await self.emails.list_for_supplier(supplier.id)

    async def emails_by_supplier(
        self, suppliers: Sequence[Supplier]
    ) -> dict[uuid.UUID, list[SupplierEmail]]:
        return await self.emails.list_for_suppliers([s.id for s in suppliers])

    async def add_email(
        self, supplier_id: uuid.UUID, email: str, kind: str = "to"
    ) -> SupplierEmail:
        supplier = await self.get(supplier_id)
        record = await self._add_email(supplier, email, kind)
        await self.uow.commit()
        return record

    async def update_email(
        self,
        supplier_id: uuid.UUID,
        email_id: uuid.UUID,
        *,
        kind: str | None = None,
        is_active: bool | None = None,
    ) -> SupplierEmail:
        record = await self.emails.get(supplier_id, email_id)
        if record is None:
            raise NotFoundError("Email address not found.")
        if kind is not None:
            record.kind = _check_kind(kind)
        if is_active is not None:
            record.is_active = is_active
        await self.uow.commit()
        return record

    async def _add_email(self, supplier: Supplier, email: str, kind: str) -> SupplierEmail:
        record = SupplierEmail(
            id=uuid7(),
            supplier_id=supplier.id,
            email=email.strip(),
            kind=_check_kind(kind),
            is_active=True,
            created_at=self.clock(),
        )
        await self.emails.add(record)
        return record
