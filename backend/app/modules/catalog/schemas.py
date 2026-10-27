"""Customer-audience catalog schemas (ARCHITECTURE.md §4.3).

No stock field, ever (BR-1). tests/contract walks every *CustomerOut model and fails on any
stock-like field name. Admin schemas live in admin_schemas.py.
"""

import uuid

from pydantic import BaseModel, ConfigDict

from app.modules.catalog.models import Bearing
from app.modules.catalog.repository import OptionRow


class BrandCustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str


class SupplierCustomerOut(BaseModel):
    id: uuid.UUID
    name: str


class BearingOptionCustomerOut(BaseModel):
    id: uuid.UUID
    type: str | None
    brand: BrandCustomerOut
    supplier: SupplierCustomerOut

    @classmethod
    def from_row(cls, row: OptionRow) -> "BearingOptionCustomerOut":
        return cls(
            id=row.option.id,
            type=row.option.type,
            brand=BrandCustomerOut(id=row.option.brand_id, name=row.brand_name),
            supplier=SupplierCustomerOut(id=row.option.supplier_id, name=row.supplier_name),
        )


class BearingCustomerOut(BaseModel):
    """A bearing number with its active options grouped under it (FR-CAT-3)."""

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


class BearingListCustomerOut(BaseModel):
    items: list[BearingCustomerOut]
    total: int
