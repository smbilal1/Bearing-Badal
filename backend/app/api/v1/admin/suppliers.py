"""Suppliers and their notification emails (FR-ADM-1, FR-ADM-3). Staff can view; changes need
the admin role."""

import uuid

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_admin, get_supplier_admin_service, require_admin_role
from app.modules.auth.service import AdminPrincipal
from app.modules.suppliers.admin_service import NewSupplierEmail, SupplierAdminService
from app.modules.suppliers.schemas import (
    SupplierAdminOut,
    SupplierCreateIn,
    SupplierEmailIn,
    SupplierEmailOut,
    SupplierEmailUpdateIn,
    SupplierListOut,
    SupplierUpdateIn,
)

router = APIRouter(prefix="/suppliers", tags=["admin catalog"])


@router.get("")
async def list_suppliers(
    q: str | None = Query(default=None, max_length=100),
    is_active: bool | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    _: AdminPrincipal = Depends(get_current_admin),
    service: SupplierAdminService = Depends(get_supplier_admin_service),
) -> SupplierListOut:
    items, total = await service.search(q=q, is_active=is_active, offset=offset, limit=limit)
    emails = await service.emails_by_supplier(items)
    return SupplierListOut(
        items=[SupplierAdminOut.from_model(s, emails[s.id]) for s in items], total=total
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_supplier(
    body: SupplierCreateIn,
    _: AdminPrincipal = Depends(require_admin_role),
    service: SupplierAdminService = Depends(get_supplier_admin_service),
) -> SupplierAdminOut:
    supplier, emails = await service.create(
        name=body.name,
        notes=body.notes,
        emails=[NewSupplierEmail(email=e.email, kind=e.kind) for e in body.emails],
    )
    return SupplierAdminOut.from_model(supplier, emails)


@router.get("/{supplier_id}")
async def get_supplier(
    supplier_id: uuid.UUID,
    _: AdminPrincipal = Depends(get_current_admin),
    service: SupplierAdminService = Depends(get_supplier_admin_service),
) -> SupplierAdminOut:
    supplier = await service.get(supplier_id)
    return SupplierAdminOut.from_model(supplier, await service.list_emails(supplier.id))


@router.patch("/{supplier_id}")
async def update_supplier(
    supplier_id: uuid.UUID,
    body: SupplierUpdateIn,
    _: AdminPrincipal = Depends(require_admin_role),
    service: SupplierAdminService = Depends(get_supplier_admin_service),
) -> SupplierAdminOut:
    """Set is_active to false to stop using a supplier; suppliers are never deleted."""
    supplier = await service.update(supplier_id, body.model_dump(exclude_unset=True))
    return SupplierAdminOut.from_model(supplier, await service.list_emails(supplier.id))


@router.post("/{supplier_id}/emails", status_code=status.HTTP_201_CREATED)
async def add_supplier_email(
    supplier_id: uuid.UUID,
    body: SupplierEmailIn,
    _: AdminPrincipal = Depends(require_admin_role),
    service: SupplierAdminService = Depends(get_supplier_admin_service),
) -> SupplierEmailOut:
    return SupplierEmailOut.model_validate(
        await service.add_email(supplier_id, body.email, body.kind)
    )


@router.patch("/{supplier_id}/emails/{email_id}")
async def update_supplier_email(
    supplier_id: uuid.UUID,
    email_id: uuid.UUID,
    body: SupplierEmailUpdateIn,
    _: AdminPrincipal = Depends(require_admin_role),
    service: SupplierAdminService = Depends(get_supplier_admin_service),
) -> SupplierEmailOut:
    return SupplierEmailOut.model_validate(
        await service.update_email(supplier_id, email_id, kind=body.kind, is_active=body.is_active)
    )
