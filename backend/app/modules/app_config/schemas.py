from pydantic import BaseModel, Field


class AppConfigOut(BaseModel):
    """Read by the mobile app before login. If its version is lower, it must force an update."""

    min_mobile_version: str | None


class MinMobileVersionIn(BaseModel):
    min_mobile_version: str = Field(min_length=5, max_length=14, examples=["1.4.0"])
