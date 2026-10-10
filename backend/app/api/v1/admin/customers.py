"""Customer management (FR-ADM-4). Staff can view; changes need the admin role."""

import uuid

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_admin, get_customer_admin_service, require_admin_role
from app.modules.auth.service import AdminPrincipal
from app.modules.customers.admin_service import CustomerAdminService
from app.modules.customers.schemas import (
    CustomerAdminOut,
    CustomerCreatedOut,
    CustomerCreateIn,
    CustomerListOut,
    CustomerUpdateIn,
    PhoneIn,
    PhoneOut,
    SetupCodeOut,
)

router = APIRouter(prefix="/customers", tags=["admin customers"])


@router.get("")
async def list_customers(
    q: str | None = Query(default=None, max_length=100),
    is_active: bool | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    _: AdminPrincipal = Depends(get_current_admin),
    service: CustomerAdminService = Depends(get_customer_admin_service),
) -> CustomerListOut:
    items, total = await service.search(q=q, is_active=is_active, offset=offset, limit=limit)
    return CustomerListOut(items=[CustomerAdminOut.from_model(c) for c in items], total=total)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_customer(
    body: CustomerCreateIn,
    principal: AdminPrincipal = Depends(require_admin_role),
    service: CustomerAdminService = Depends(get_customer_admin_service),
) -> CustomerCreatedOut:
    """Returns a one-time setup code for the customer's first login. It is shown only once."""
    customer, setup_code = await service.create(
        username=body.username,
        company_name=body.company_name,
        contact_name=body.contact_name,
        email=body.email,
        notes=body.notes,
        created_by=principal.admin_id,
    )
    return CustomerCreatedOut(
        customer=CustomerAdminOut.from_model(customer), setup=SetupCodeOut.from_code(setup_code)
    )


@router.get("/{customer_id}")
async def get_customer(
    customer_id: uuid.UUID,
    _: AdminPrincipal = Depends(get_current_admin),
    service: CustomerAdminService = Depends(get_customer_admin_service),
) -> CustomerAdminOut:
    return CustomerAdminOut.from_model(await service.get(customer_id))


@router.patch("/{customer_id}")
async def update_customer(
    customer_id: uuid.UUID,
    body: CustomerUpdateIn,
    _: AdminPrincipal = Depends(require_admin_role),
    service: CustomerAdminService = Depends(get_customer_admin_service),
) -> CustomerAdminOut:
    changes = body.model_dump(exclude_unset=True)
    return CustomerAdminOut.from_model(await service.update(customer_id, changes))


@router.post("/{customer_id}/deactivate")
async def deactivate_customer(
    customer_id: uuid.UUID,
    _: AdminPrincipal = Depends(require_admin_role),
    service: CustomerAdminService = Depends(get_customer_admin_service),
) -> CustomerAdminOut:
    """Blocks app and WhatsApp access from the next request and signs out every device."""
    return CustomerAdminOut.from_model(await service.deactivate(customer_id))


@router.post("/{customer_id}/activate")
async def activate_customer(
    customer_id: uuid.UUID,
    _: AdminPrincipal = Depends(require_admin_role),
    service: CustomerAdminService = Depends(get_customer_admin_service),
) -> CustomerAdminOut:
    return CustomerAdminOut.from_model(await service.activate(customer_id))


@router.post("/{customer_id}/reset-credential")
async def reset_credential(
    customer_id: uuid.UUID,
    _: AdminPrincipal = Depends(require_admin_role),
    service: CustomerAdminService = Depends(get_customer_admin_service),
) -> SetupCodeOut:
    """Clears the password, signs out every device, and returns a new one-time setup code."""
    return SetupCodeOut.from_code(await service.reset_credential(customer_id))


@router.post("/{customer_id}/revoke-sessions", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_sessions(
    customer_id: uuid.UUID,
    _: AdminPrincipal = Depends(require_admin_role),
    service: CustomerAdminService = Depends(get_customer_admin_service),
) -> None:
    await service.revoke_sessions(customer_id)


@router.get("/{customer_id}/phones")
async def list_phones(
    customer_id: uuid.UUID,
    _: AdminPrincipal = Depends(get_current_admin),
    service: CustomerAdminService = Depends(get_customer_admin_service),
) -> list[PhoneOut]:
    return [PhoneOut.model_validate(p) for p in await service.list_phones(customer_id)]


@router.post("/{customer_id}/phones", status_code=status.HTTP_201_CREATED)
async def add_phone(
    customer_id: uuid.UUID,
    body: PhoneIn,
    _: AdminPrincipal = Depends(require_admin_role),
    service: CustomerAdminService = Depends(get_customer_admin_service),
) -> PhoneOut:
    return PhoneOut.model_validate(await service.add_phone(customer_id, body.phone))


@router.post("/{customer_id}/phones/{phone_id}/deactivate")
async def deactivate_phone(
    customer_id: uuid.UUID,
    phone_id: uuid.UUID,
    _: AdminPrincipal = Depends(require_admin_role),
    service: CustomerAdminService = Depends(get_customer_admin_service),
) -> PhoneOut:
    return PhoneOut.model_validate(await service.deactivate_phone(customer_id, phone_id))
