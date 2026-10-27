"""Customer-audience catalog schemas (ARCHITECTURE.md §4.3).

No stock field, ever (BR-1), and no supplier: suppliers are internal (changed 2026-10-27).
tests/contract walks every *CustomerOut model and fails on any stock-like or supplier field
name. Admin schemas live in admin_schemas.py.
"""

import uuid

from pydantic import BaseModel, ConfigDict

from app.modules.catalog.models import Bearing
from app.modules.catalog.repository import ListingRow, OptionRow
from app.modules.catalog.service import SearchResult


class BrandCustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str


class BearingOptionCustomerOut(BaseModel):
    id: uuid.UUID
    type: str | None
    city: str | None
    brand: BrandCustomerOut

    @classmethod
    def from_row(cls, row: OptionRow) -> "BearingOptionCustomerOut":
        return cls(
            id=row.option.id,
            type=row.option.type,
            city=row.option.city,
            brand=BrandCustomerOut(id=row.option.brand_id, name=row.brand_name),
        )


class BearingCustomerOut(BaseModel):
    """A bearing number with its active options (bearing detail, FR-CAT-3)."""

    id: uuid.UUID
    number: str
    description: str | None
    options: list[BearingOptionCustomerOut]

    @classmethod
    def from_parts(cls, bearing: Bearing, options: list[OptionRow]) -> "BearingCustomerOut":
        return cls(
            id=bearing.id,
            number=bearing.number,
            description=bearing.description,
            options=[BearingOptionCustomerOut.from_row(o) for o in options],
        )


class BearingListingCustomerOut(BaseModel):
    """One search result card: one bearing number in one brand. option_id is what the
    availability check and the quote request take."""

    option_id: uuid.UUID
    bearing_id: uuid.UUID
    bearing_number: str
    description: str | None
    brand: BrandCustomerOut
    type: str | None
    city: str | None

    @classmethod
    def from_row(cls, row: ListingRow) -> "BearingListingCustomerOut":
        return cls(
            option_id=row.option.id,
            bearing_id=row.option.bearing_id,
            bearing_number=row.bearing_number,
            description=row.bearing_description,
            brand=BrandCustomerOut(id=row.option.brand_id, name=row.brand_name),
            type=row.option.type,
            city=row.option.city,
        )


class SearchFiltersCustomerOut(BaseModel):
    """The choices for the brand and city filters, for this search."""

    brands: list[BrandCustomerOut]
    cities: list[str]


class BearingSearchCustomerOut(BaseModel):
    items: list[BearingListingCustomerOut]
    total: int
    filters: SearchFiltersCustomerOut

    @classmethod
    def from_result(cls, result: SearchResult) -> "BearingSearchCustomerOut":
        return cls(
            items=[BearingListingCustomerOut.from_row(r) for r in result.items],
            total=result.total,
            filters=SearchFiltersCustomerOut(
                brands=[BrandCustomerOut(id=i, name=n) for i, n in result.filters.brands],
                cities=result.filters.cities,
            ),
        )
