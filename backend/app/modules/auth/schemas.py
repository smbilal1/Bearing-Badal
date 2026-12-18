import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.modules.auth.passwords import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH
from app.modules.auth.service import IssuedTokens


class CustomerLoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254, examples=["buyer@company.com"])
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class SetPasswordIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    setup_code: str = Field(min_length=1, max_length=32, examples=["K7QM-3XPA-W9TD"])
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)


class SignupIn(BaseModel):
    email: EmailStr = Field(examples=["buyer@company.com"])
    phone: str = Field(min_length=8, max_length=24, examples=["+923001234567"])
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)


class VerifyEmailIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    code: str = Field(min_length=1, max_length=12, examples=["482913"])
    # The password given at sign-up: proves the code is used by the person who signed up.
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class ResendCodeIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class SignupAcceptedOut(BaseModel):
    """Always the same answer, so the endpoint does not reveal which emails have accounts."""

    message: str = "If this email can be registered, a verification code has been sent to it."
    code_expires_in_seconds: int


class AdminLoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class AdminForgotPasswordIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class AdminForgotPasswordOut(BaseModel):
    """Always the same answer, so the endpoint does not reveal which emails are admins."""

    message: str = "If this email belongs to an admin account, a reset link has been sent to it."


class AdminResetPasswordIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)


class AdminChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=200)


class TokenPairOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 (OAuth token type)
    access_expires_at: datetime
    refresh_expires_at: datetime

    @classmethod
    def from_issued(cls, issued: IssuedTokens) -> "TokenPairOut":
        return cls(
            access_token=issued.access_token,
            refresh_token=issued.refresh_token,
            access_expires_at=issued.access_expires_at,
            refresh_expires_at=issued.refresh_expires_at,
        )


class AdminMeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: str
