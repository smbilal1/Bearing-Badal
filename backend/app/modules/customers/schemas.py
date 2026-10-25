import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.modules.customers.access import AccessStatus
from app.modules.customers.admin_service import SetupCode
from app.modules.customers.models import Customer

# --- Customer audience -------------------------------------------------------------------


class CustomerMeOut(BaseModel):
    """What a customer sees about themselves. No admin notes, no credential state.

    access_status is "trial" until an admin approves the account, then "approved". During the
    trial, show the user when it ends (trial_ends_at).
    """

    id: uuid.UUID
    email: str
    phone: str | None
    company_name: str | None
    contact_name: str | None
    access_status: AccessStatus
    trial_ends_at: datetime | None

    @classmethod
    def from_model(cls, customer: Customer, status: AccessStatus) -> "CustomerMeOut":
        return cls(
            id=customer.id,
            email=customer.email,
            phone=customer.phone_e164,
            company_name=customer.company_name,
            contact_name=customer.contact_name,
            access_status=status,
            trial_ends_at=customer.trial_ends_at if customer.approved_at is None else None,
        )


# --- Admin audience ----------------------------------------------------------------------


class CustomerCreateIn(BaseModel):
    """The customer logs in with this email after choosing a password with the setup code."""

    email: EmailStr = Field(examples=["buyer@company.com"])
    company_name: str | None = Field(default=None, max_length=200)
    contact_name: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, min_length=8, max_length=24)
    notes: str | None = Field(default=None, max_length=2000)


class CustomerUpdateIn(BaseModel):
    """Only the fields sent are changed. Changing the email changes the customer's login."""

    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=8, max_length=24)
    company_name: str | None = Field(default=None, max_length=200)
    contact_name: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)


class CustomerAdminOut(BaseModel):
    id: uuid.UUID
    email: str
    phone: str | None
    company_name: str | None
    contact_name: str | None
    notes: str | None
    # approved | trial | trial_expired (blocked until approved) | deactivated
    access_status: AccessStatus
    signed_up: bool  # True: self sign-up; False: created by an admin
    email_verified_at: datetime | None
    trial_ends_at: datetime | None
    approved_at: datetime | None
    is_active: bool
    has_password: bool
    setup_pending: bool
    deactivated_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, customer: Customer, status: AccessStatus) -> "CustomerAdminOut":
        return cls(
            id=customer.id,
            email=customer.email,
            phone=customer.phone_e164,
            company_name=customer.company_name,
            contact_name=customer.contact_name,
            notes=customer.notes,
            access_status=status,
            signed_up=customer.created_by is None and customer.email_verified_at is not None,
            email_verified_at=customer.email_verified_at,
            trial_ends_at=customer.trial_ends_at,
            approved_at=customer.approved_at,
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
