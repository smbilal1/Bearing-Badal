"""Application settings, loaded from environment variables and backend/.env."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    env: Literal["dev", "staging", "prod"] = "dev"
    app_name: str = "bearings-backend"
    log_level: str = "INFO"
    cors_origins: Annotated[list[str], NoDecode] = []
    business_timezone: str = "Asia/Karachi"

    # Database: pooled URL for the app and workers, direct URL for migrations (NFR-B3).
    database_url: SecretStr
    database_url_direct: SecretStr
    # Separate database for integration tests. Never the same as database_url.
    test_database_url: SecretStr | None = None
    db_pool_size: int = 5
    db_max_overflow: int = 5
    db_connect_timeout_seconds: float = 10
    db_connect_retries: int = 3
    # /readyz query timeout. A pool checkout + query is several round trips, so keep headroom
    # when the app runs far from the Neon region (e.g. local dev).
    db_ready_timeout_seconds: float = 5

    # Auth (FR-AUTH-*). Tokens are opaque and stored only as HMAC-SHA256(pepper, token).
    token_hash_pepper: SecretStr
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 90  # customers: sliding, so the app stays logged in
    admin_refresh_token_ttl_hours: int = 12
    # A rotated refresh token presented again within this window is refused without revoking
    # the session family (two parallel refreshes from one app); later reuse revokes it.
    refresh_reuse_grace_seconds: int = 30
    login_max_failures: int = 5  # per account, per lockout window
    login_ip_max_failures: int = 50  # per client IP, per lockout window
    login_lockout_minutes: int = 15
    setup_code_ttl_days: int = 7

    # Self sign-up: email code, then a trial until an admin approves the account.
    trial_days: int = 7
    signup_code_ttl_minutes: int = 10
    signup_code_max_attempts: int = 5  # wrong codes before the code stops working
    signup_resend_cooldown_seconds: int = 60
    signup_codes_per_email_per_hour: int = 5
    signups_per_ip_per_hour: int = 20
    # TEMPORARY, for testing without an email account: every sign-up code is this value
    # (e.g. 000000) instead of a random one. Refused when ENV=prod. Remove once email works.
    signup_test_code: str | None = None

    # Availability anti-probing (FR-AV-3, FR-AV-4). A quote's server-side re-check counts too,
    # so each quote uses two of the per-option checks (one check + one re-check).
    availability_max_qty: int = 100_000
    availability_checks_per_option_per_day: int = 10
    availability_checks_per_day: int = 200

    # Email (FR-MAIL-*). Only the fake sender exists until a provider is chosen; the outbox
    # worker refuses to start with it in prod (it would mark emails sent without sending).
    email_provider: Literal["fake"] = "fake"
    email_from: str = "quotes@example.com"
    business_inbox_email: str = ""  # internal quote notifications (FR-MAIL-1)
    email_send_timeout_seconds: float = 30

    # Workers
    outbox_poll_interval_seconds: float = 2
    outbox_batch_size: int = 20
    outbox_lease_seconds: int = 300  # must stay well above email_send_timeout_seconds
    outbox_max_attempts: int = 8
    outbox_retry_base_seconds: int = 30  # doubles per attempt, capped at one hour
    housekeeping_interval_seconds: float = 3600

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("test_database_url", mode="before")
    @classmethod
    def _empty_means_unset(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("signup_test_code", mode="before")
    @classmethod
    def _blank_test_code_is_unset(cls, value: object) -> object:
        return None if value == "" else value

    @model_validator(mode="after")
    def _test_code_is_dev_only(self) -> "Settings":
        if self.signup_test_code is not None:
            if not (len(self.signup_test_code) == 6 and self.signup_test_code.isdigit()):
                raise ValueError("SIGNUP_TEST_CODE must be 6 digits, e.g. 000000.")
            if self.is_prod:
                raise ValueError("SIGNUP_TEST_CODE is for testing only; not allowed in prod.")
        return self

    @property
    def is_prod(self) -> bool:
        return self.env == "prod"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # required values come from the environment
