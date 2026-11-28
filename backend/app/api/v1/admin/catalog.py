"""Brands, bearings, options and stock (FR-ADM-1). Staff can view; changes need the admin role.

Catalog rows are never deleted: set is_active to false instead.
"""

import uuid

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_catalog_admin_service, get_current_admin, require_admin_role
from app.modules.auth.service import AdminPrincipal
from app.modules.catalog.admin_schemas import (
    BearingAdminOut,
    BearingCreateIn,
    BearingDetailAdminOut,
    BearingListOut,
    BearingOptionAdminOut,
    BearingUpdateIn,
    BrandAdminOut,
    BrandCreateIn,
    BrandListOut,
    BrandUpdateIn,
    CatalogEntryIn,
    CatalogEntryOut,
    OptionCreateIn,
    OptionListOut,
    OptionUpdateIn,
    StockIn,
)
from app.modules.catalog.admin_service import CatalogAdminService

router = APIRouter(tags=["admin catalog"])

# --- Brands ------------------------------------------------------------------------------


@router.get("/brands")
async def list_brands(
    q: str | None = Query(default=None, max_length=100),
    is_active: bool | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    _: AdminPrincipal = Depends(get_current_admin),
    service: CatalogAdminService = Depends(get_catalog_admin_service),
) -> BrandListOut:
    items, total = await service.search_brands(q=q, is_active=is_active, offset=offset, limit=limit)
    return BrandListOut(items=[BrandAdminOut.model_validate(b) for b in items], total=total)


@router.post("/brands", status_code=status.HTTP_201_CREATED)
async def create_brand(
    body: BrandCreateIn,
    _: AdminPrincipal = Depends(require_admin_role),
    service: CatalogAdminService = Depends(get_catalog_admin_service),
) -> BrandAdminOut:
    return BrandAdminOut.model_validate(await service.create_brand(body.name))


@router.get("/brands/{brand_id}")
async def get_brand(
    brand_id: uuid.UUID,
    _: AdminPrincipal = Depends(get_current_admin),
    service: CatalogAdminService = Depends(get_catalog_admin_service),
) -> BrandAdminOut:
    return BrandAdminOut.model_validate(await service.get_brand(brand_id))


@router.patch("/brands/{brand_id}")
async def update_brand(
    brand_id: uuid.UUID,
    body: BrandUpdateIn,
    _: AdminPrincipal = Depends(require_admin_role),
    service: CatalogAdminService = Depends(get_catalog_admin_service),
) -> BrandAdminOut:
    changes = body.model_dump(exclude_unset=True)
    return BrandAdminOut.model_validate(await service.update_brand(brand_id, changes))


# --- Bearings ----------------------------------------------------------------------------


@router.get("/bearings")
async def search_bearings(
    q: str | None = Query(
        default=None, max_length=100, description="Bearing number, brand or supplier name"
    ),
    brand_id: uuid.UUID | None = None,
    supplier_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    _: AdminPrincipal = Depends(get_current_admin),
    service: CatalogAdminService = Depends(get_catalog_admin_service),
) -> BearingListOut:
    """Formatting-tolerant: '6205-2RS' and '6205 2rs' find the same bearing (FR-CAT-2)."""
    items, total = await service.search_bearings(
        q=q,
        brand_id=brand_id,
        supplier_id=supplier_id,
        is_active=is_active,
        offset=offset,
        limit=limit,
    )
    return BearingListOut(items=[BearingAdminOut.model_validate(b) for b in items], total=total)


@router.post("/bearings", status_code=status.HTTP_201_CREATED)
async def create_bearing(
    body: BearingCreateIn,
    _: AdminPrincipal = Depends(require_admin_role),
    service: CatalogAdminService = Depends(get_catalog_admin_service),
) -> BearingAdminOut:
    return BearingAdminOut.model_validate(
        await service.create_bearing(body.number, body.description)
    )


@router.get("/bearings/{bearing_id}")
async def get_bearing(
    bearing_id: uuid.UUID,
    _: AdminPrincipal = Depends(get_current_admin),
    service: CatalogAdminService = Depends(get_catalog_admin_service),
) -> BearingDetailAdminOut:
    """The bearing with all its options, active or not, including stock."""
    bearing, options = await service.bearing_detail(bearing_id)
    return BearingDetailAdminOut.from_parts(bearing, options)


@router.patch("/bearings/{bearing_id}")
async def update_bearing(
    bearing_id: uuid.UUID,
    body: BearingUpdateIn,
    _: AdminPrincipal = Depends(require_admin_role),
    service: CatalogAdminService = Depends(get_catalog_admin_service),
) -> BearingAdminOut:
    changes = body.model_dump(exclude_unset=True)
    return BearingAdminOut.model_validate(await service.update_bearing(bearing_id, changes))


# --- Options and stock -------------------------------------------------------------------


@router.get("/options")
async def list_options(
    bearing_id: uuid.UUID | None = None,
    brand_id: uuid.UUID | None = None,
    supplier_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    _: AdminPrincipal = Depends(get_current_admin),
    service: CatalogAdminService = Depends(get_catalog_admin_service),
) -> OptionListOut:
    items, total = await service.list_options(
        bearing_id=bearing_id,
        brand_id=brand_id,
        supplier_id=supplier_id,
        is_active=is_active,
        offset=offset,
        limit=limit,
    )
    return OptionListOut(items=[BearingOptionAdminOut.from_row(r) for r in items], total=total)


@router.post("/options", status_code=status.HTTP_201_CREATED)
async def create_option(
    body: OptionCreateIn,
    principal: AdminPrincipal = Depends(require_admin_role),
    service: CatalogAdminService = Depends(get_catalog_admin_service),
) -> BearingOptionAdminOut:
    row = await service.create_option(
        bearing_id=body.bearing_id,
        brand_id=body.brand_id,
        supplier_id=body.supplier_id,
        type=body.type,
        supplier_part_no=body.supplier_part_no,
        city=body.city,
        qty=body.stock,
        price=body.price,
        admin_id=principal.admin_id,
    )
    return BearingOptionAdminOut.from_row(row)


@router.post("/catalog-entries")
async def save_catalog_entry(
    body: CatalogEntryIn,
    response: Response,
    principal: AdminPrincipal = Depends(require_admin_role),
    service: CatalogAdminService = Depends(get_catalog_admin_service),
) -> CatalogEntryOut:
    """Data entry form: one stock-list row (bearing number, brand, optional supplier, city,
    stock, price). 201 when a new option was created, 200 when an existing one was updated."""
    row, created = await service.save_entry(
        bearing_number=body.bearing_number,
        brand=body.brand,
        supplier_id=body.supplier_id,
        type=body.type,
        city=body.city,
        description=body.description,
        qty=body.stock,
        price=body.price,
        admin_id=principal.admin_id,
    )
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return CatalogEntryOut(option=BearingOptionAdminOut.from_row(row), created=created)


@router.get("/options/{option_id}")
async def get_option(
    option_id: uuid.UUID,
    _: AdminPrincipal = Depends(get_current_admin),
    service: CatalogAdminService = Depends(get_catalog_admin_service),
) -> BearingOptionAdminOut:
    return BearingOptionAdminOut.from_row(await service.get_option(option_id))


@router.patch("/options/{option_id}")
async def update_option(
    option_id: uuid.UUID,
    body: OptionUpdateIn,
    _: AdminPrincipal = Depends(require_admin_role),
    service: CatalogAdminService = Depends(get_catalog_admin_service),
) -> BearingOptionAdminOut:
    return BearingOptionAdminOut.from_row(await service.update_option(option_id, body.changes()))


@router.patch("/options/{option_id}/stock")
async def set_stock(
    option_id: uuid.UUID,
    body: StockIn,
    principal: AdminPrincipal = Depends(require_admin_role),
    service: CatalogAdminService = Depends(get_catalog_admin_service),
) -> BearingOptionAdminOut:
    """Stock and price, edited by hand (FR-ADM-1). Only the fields sent are changed."""
    row = await service.set_stock(
        option_id,
        body.stock,
        principal.admin_id,
        price=body.price,
        set_price=body.price_sent,
    )
    return BearingOptionAdminOut.from_row(row)
