"""Admin-audience supplier schemas. Customers see a supplier only as a name
(app/modules/catalog/schemas.py)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.modules.suppliers.models import Supplier, SupplierEmail

EmailKind = Literal["to", "cc"]


class SupplierEmailIn(BaseModel):
    email: EmailStr
    kind: EmailKind = "to"


class SupplierEmailUpdateIn(BaseModel):
    kind: EmailKind | None = None
    is_active: bool | None = None


class SupplierEmailOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    kind: str
    is_active: bool


class SupplierCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=200, examples=["Karachi Bearing House"])
    notes: str | None = Field(default=None, max_length=2000)
    emails: list[SupplierEmailIn] = Field(default_factory=list, max_length=20)


class SupplierUpdateIn(BaseModel):
    """Only the fields sent are changed."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None


class SupplierAdminOut(BaseModel):
    id: uuid.UUID
    name: str
    notes: str | None
    is_active: bool
    emails: list[SupplierEmailOut]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, supplier: Supplier, emails: list[SupplierEmail]) -> "SupplierAdminOut":
        return cls(
            id=supplier.id,
            name=supplier.name,
            notes=supplier.notes,
            is_active=supplier.is_active,
            emails=[SupplierEmailOut.model_validate(e) for e in emails],
            created_at=supplier.created_at,
            updated_at=supplier.updated_at,
        )


class SupplierListOut(BaseModel):
    items: list[SupplierAdminOut]
    total: int
