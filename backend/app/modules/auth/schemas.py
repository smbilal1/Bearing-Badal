import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.auth.passwords import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH
from app.modules.auth.service import IssuedTokens


class CustomerLoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)
    device_label: str | None = Field(default=None, max_length=100, examples=["Pixel 8"])


class SetPasswordIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    setup_code: str = Field(min_length=1, max_length=32, examples=["K7QM-3XPA-W9TD"])
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)
    device_label: str | None = Field(default=None, max_length=100)


class AdminLoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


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
