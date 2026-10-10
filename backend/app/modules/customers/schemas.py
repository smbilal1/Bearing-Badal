import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.modules.customers.admin_service import SetupCode
from app.modules.customers.models import Customer

# --- Customer audience -------------------------------------------------------------------


class CustomerMeOut(BaseModel):
    """What a customer sees about themselves. No admin notes, no credential state."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    company_name: str
    contact_name: str | None
    email: str | None


# --- Admin audience ----------------------------------------------------------------------


class CustomerCreateIn(BaseModel):
    username: str = Field(min_length=3, max_length=64, examples=["acme.traders"])
    company_name: str = Field(min_length=1, max_length=200)
    contact_name: str | None = Field(default=None, max_length=200)
    email: EmailStr | None = None
    notes: str | None = Field(default=None, max_length=2000)


class CustomerUpdateIn(BaseModel):
    """Only the fields sent are changed."""

    company_name: str | None = Field(default=None, min_length=1, max_length=200)
    contact_name: str | None = Field(default=None, max_length=200)
    email: EmailStr | None = None
    notes: str | None = Field(default=None, max_length=2000)


class CustomerAdminOut(BaseModel):
    id: uuid.UUID
    username: str
    company_name: str
    contact_name: str | None
    email: str | None
    notes: str | None
    is_active: bool
    has_password: bool
    setup_pending: bool
    deactivated_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, customer: Customer) -> "CustomerAdminOut":
        return cls(
            id=customer.id,
            username=customer.username,
            company_name=customer.company_name,
            contact_name=customer.contact_name,
            email=customer.email,
            notes=customer.notes,
            is_active=customer.is_active,
            has_password=customer.password_hash is not None,
            setup_pending=customer.setup_code_hash is not None,
            deactivated_at=customer.deactivated_at,
            created_at=customer.created_at,
            updated_at=customer.updated_at,
        )


class CustomerListOut(BaseModel):
    items: list[CustomerAdminOut]
    total: int


class SetupCodeOut(BaseModel):
    """Give this code to the customer. It is shown only once and works only once."""

    setup_code: str
    expires_at: datetime

    @classmethod
    def from_code(cls, code: SetupCode) -> "SetupCodeOut":
        return cls(setup_code=code.code, expires_at=code.expires_at)


class CustomerCreatedOut(BaseModel):
    customer: CustomerAdminOut
    setup: SetupCodeOut


class PhoneIn(BaseModel):
    phone: str = Field(min_length=8, max_length=24, examples=["+923001234567"])


class PhoneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    phone_e164: str
    is_active: bool
    created_at: datetime
