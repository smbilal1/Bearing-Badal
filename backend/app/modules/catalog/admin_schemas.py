"""Admin-audience catalog schemas. The only schemas that carry stock (BR-1)."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.modules.catalog.admin_repository import OptionAdminRow
from app.modules.catalog.importer import MAX_STOCK_QTY
from app.modules.catalog.models import Bearing, CatalogImport

# --- Brands ------------------------------------------------------------------------------


class BrandCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=200, examples=["SKF"])


class BrandUpdateIn(BaseModel):
    """Only the fields sent are changed."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    is_active: bool | None = None


class BrandAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class BrandListOut(BaseModel):
    items: list[BrandAdminOut]
    total: int


# --- Bearings ----------------------------------------------------------------------------


class BearingCreateIn(BaseModel):
    number: str = Field(min_length=1, max_length=64, examples=["6205-2RS"])
    description: str | None = Field(default=None, max_length=500)


class BearingUpdateIn(BaseModel):
    """Only the fields sent are changed."""

    number: str | None = Field(default=None, min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None


class BearingAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    number: str
    number_normalized: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class BearingListOut(BaseModel):
    items: list[BearingAdminOut]
    total: int


# --- Options -----------------------------------------------------------------------------


class OptionCreateIn(BaseModel):
    bearing_id: uuid.UUID
    brand_id: uuid.UUID
    supplier_id: uuid.UUID
    type: str | None = Field(default=None, max_length=50, examples=["2RS"])
    supplier_part_no: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100, examples=["Lahore"])
    stock: int = Field(default=0, ge=0, le=MAX_STOCK_QTY)


class OptionUpdateIn(BaseModel):
    """Only the fields sent are changed. Stock has its own endpoint."""

    brand_id: uuid.UUID | None = None
    supplier_id: uuid.UUID | None = None
    type: str | None = Field(default=None, max_length=50)
    supplier_part_no: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100, description="null or '' clears it")
    is_active: bool | None = None

    def changes(self) -> dict[str, Any]:
        changes = self.model_dump(exclude_unset=True)
        for field in ("brand_id", "supplier_id"):
            if field in changes and changes[field] is None:
                del changes[field]  # cannot be cleared
        return changes


class StockIn(BaseModel):
    stock: int = Field(ge=0, le=MAX_STOCK_QTY)


class NamedOut(BaseModel):
    id: uuid.UUID
    name: str


class BearingOptionAdminOut(BaseModel):
    id: uuid.UUID
    bearing_id: uuid.UUID
    bearing_number: str
    brand: NamedOut
    supplier: NamedOut
    type: str | None
    supplier_part_no: str | None
    city: str | None
    is_active: bool
    stock: int
    stock_updated_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_row(cls, row: OptionAdminRow) -> "BearingOptionAdminOut":
        option = row.option
        return cls(
            id=option.id,
            bearing_id=option.bearing_id,
            bearing_number=row.bearing_number,
            brand=NamedOut(id=option.brand_id, name=row.brand_name),
            supplier=NamedOut(id=option.supplier_id, name=row.supplier_name),
            type=option.type,
            supplier_part_no=option.supplier_part_no,
            city=option.city,
            is_active=option.is_active,
            stock=row.qty,
            stock_updated_at=row.stock_updated_at,
            created_at=option.created_at,
            updated_at=option.updated_at,
        )


class OptionListOut(BaseModel):
    items: list[BearingOptionAdminOut]
    total: int


class BearingDetailAdminOut(BearingAdminOut):
    options: list[BearingOptionAdminOut]

    @classmethod
    def from_parts(cls, bearing: Bearing, options: list[OptionAdminRow]) -> "BearingDetailAdminOut":
        return cls(
            **BearingAdminOut.model_validate(bearing).model_dump(),
            options=[BearingOptionAdminOut.from_row(o) for o in options],
        )


# --- Imports -----------------------------------------------------------------------------


class ImportSummaryOut(BaseModel):
    bearings_created: int = 0
    bearings_updated: int = 0
    options_created: int = 0
    options_updated: int = 0
    stock_updated: int = 0
    unchanged: int = 0


class ImportRowErrorOut(BaseModel):
    line: int
    column: str | None
    message: str


class CatalogImportOut(BaseModel):
    id: uuid.UUID
    filename: str
    status: str
    rows_total: int
    rows_ok: int
    rows_error: int
    summary: ImportSummaryOut
    created_at: datetime
    applied_at: datetime | None
    reverted_at: datetime | None

    @classmethod
    def from_model(cls, record: CatalogImport) -> "CatalogImportOut":
        return cls(
            id=record.id,
            filename=record.filename,
            status=record.status,
            rows_total=record.rows_total,
            rows_ok=record.rows_ok,
            rows_error=record.rows_error,
            summary=ImportSummaryOut.model_validate(record.summary or {}),
            created_at=record.created_at,
            applied_at=record.applied_at,
            reverted_at=record.reverted_at,
        )


class CatalogImportDetailOut(CatalogImportOut):
    """`errors` lists up to the first 1000 problems, each with its file line number."""

    errors: list[ImportRowErrorOut]

    @classmethod
    def from_record(cls, record: CatalogImport) -> "CatalogImportDetailOut":
        return cls(
            **CatalogImportOut.from_model(record).model_dump(),
            errors=[ImportRowErrorOut.model_validate(e) for e in record.error_report or []],
        )


class ImportListOut(BaseModel):
    items: list[CatalogImportOut]
    total: int
