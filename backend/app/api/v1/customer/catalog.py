"""Catalog search and bearing detail for customers (FR-CAT-1..5, FR-CAT-7). No stock (BR-1)."""

import uuid

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_catalog_service, get_current_customer
from app.modules.auth.service import CustomerPrincipal
from app.modules.catalog.schemas import BearingCustomerOut, BearingListCustomerOut
from app.modules.catalog.service import MAX_PAGE_SIZE, CatalogService

router = APIRouter(prefix="/bearings", tags=["customer catalog"])


@router.get("")
async def search_bearings(
    q: str | None = Query(
        default=None, max_length=100, description="Bearing number, brand or supplier name"
    ),
    brand_id: uuid.UUID | None = None,
    supplier_id: uuid.UUID | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=MAX_PAGE_SIZE),
    _: CustomerPrincipal = Depends(get_current_customer),
    catalog: CatalogService = Depends(get_catalog_service),
) -> BearingListCustomerOut:
    """Formatting-tolerant ('6205-2RS' finds '6205 2rs'); exact matches first, then prefix,
    then similar numbers. Each bearing lists its active options (filtered by brand/supplier
    when given)."""
    items, total = await catalog.search(
        q=q, brand_id=brand_id, supplier_id=supplier_id, offset=offset, limit=limit
    )
    return BearingListCustomerOut(
        items=[BearingCustomerOut.from_parts(i.bearing, i.options) for i in items], total=total
    )


@router.get("/{bearing_id}")
async def get_bearing(
    bearing_id: uuid.UUID,
    _: CustomerPrincipal = Depends(get_current_customer),
    catalog: CatalogService = Depends(get_catalog_service),
) -> BearingCustomerOut:
    found = await catalog.get_bearing(bearing_id)
    return BearingCustomerOut.from_parts(found.bearing, found.options)
