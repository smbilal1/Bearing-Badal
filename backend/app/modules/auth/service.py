"""Authentication for customers (app) and admins (panel). FR-AUTH-1..8.

- Opaque access tokens (short-lived) + rotating refresh tokens, all DB-backed, so revocation and
  deactivation take effect on the next request (FR-AUTH-2, ARCHITECTURE.md §10 #2).
- Refresh-token reuse detection by session family. A rotated token presented again within
  `refresh_reuse_grace` (an app firing two refreshes at once) is refused without revoking the
  family; later reuse looks like theft and revokes the whole family.
- Lockout per account and per client IP, checked BEFORE the password, so a locked account
  answers the same whether the password is right or wrong (FR-AUTH-5).
- Customers and admins are separate audiences: a token of one kind is never accepted as the
  other (FR-AUTH-7).
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from uuid_utils.compat import uuid7

from app.core.clock import Clock, utcnow
from app.core.config import Settings
from app.core.exceptions import (
    AccessDeniedError,
    InvalidInputError,
    NotFoundError,
    RateLimitedError,
    UnauthenticatedError,
)
from app.core.logging import get_logger
from app.core.uow import UnitOfWork
from app.modules.auth.models import Admin, AuthSession
from app.modules.auth.passwords import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH, PasswordHasher
from app.modules.auth.repository import AdminRepository, AuthSessionRepository
from app.modules.auth.tokens import TokenHasher, new_token, normalize_setup_code
from app.modules.customers.access import access_status, has_access
from app.modules.customers.models import Customer
from app.modules.customers.repository import CustomerRepository
from app.modules.rate_limit.service import RateLimiter

log = get_logger(__name__)

type SessionKind = Literal["customer", "admin"]

INVALID_LOGIN = "Invalid email or password."
INVALID_ADMIN_LOGIN = "Invalid email or password."
INVALID_SETUP_CODE = "Invalid email or setup code."
INVALID_SESSION = "Your session has expired. Please log in again."
INVALID_TOKEN = "Invalid or expired access token."  # noqa: S105 (message, not a secret)
TOO_MANY_ATTEMPTS = "Too many failed attempts. Please try again later."
WRONG_CURRENT_PASSWORD = "Your current password is incorrect."  # noqa: S105 (message)
SAME_PASSWORD = "The new password must be different from the current one."  # noqa: S105
ACCOUNT_DISABLED = "This account is disabled. Please contact us."
TRIAL_EXPIRED = (
    "Your free trial has ended and your account is waiting for approval. Please contact us."
)

LAST_USED_RESOLUTION = timedelta(minutes=5)


@dataclass(frozen=True)
class AuthPolicy:
    access_ttl: timedelta
    customer_refresh_ttl: timedelta
    admin_refresh_ttl: timedelta
    refresh_reuse_grace: timedelta
    max_failures_per_user: int
    max_failures_per_ip: int
    lockout_window: timedelta
    setup_code_ttl: timedelta

    @classmethod
    def from_settings(cls, settings: Settings) -> "AuthPolicy":
        return cls(
            access_ttl=timedelta(minutes=settings.access_token_ttl_minutes),
            customer_refresh_ttl=timedelta(days=settings.refresh_token_ttl_days),
            admin_refresh_ttl=timedelta(hours=settings.admin_refresh_token_ttl_hours),
            refresh_reuse_grace=timedelta(seconds=settings.refresh_reuse_grace_seconds),
            max_failures_per_user=settings.login_max_failures,
            max_failures_per_ip=settings.login_ip_max_failures,
            lockout_window=timedelta(minutes=settings.login_lockout_minutes),
            setup_code_ttl=timedelta(days=settings.setup_code_ttl_days),
        )


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    refresh_token: str
    access_expires_at: datetime
    refresh_expires_at: datetime


@dataclass(frozen=True)
class CustomerPrincipal:
    customer_id: uuid.UUID
    session_id: uuid.UUID
    family_id: uuid.UUID


@dataclass(frozen=True)
class AdminPrincipal:
    admin_id: uuid.UUID
    session_id: uuid.UUID
    family_id: uuid.UUID
    role: str

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


def validate_new_password(password: str) -> None:
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        raise InvalidInputError(
            f"Password must be {MIN_PASSWORD_LENGTH} to {MAX_PASSWORD_LENGTH} characters.",
            code="weak_password",
        )


class AuthService:
    def __init__(
        self,
        *,
        uow: UnitOfWork,
        customers: CustomerRepository,
        admins: AdminRepository,
        sessions: AuthSessionRepository,
        limiter: RateLimiter,
        passwords: PasswordHasher,
        tokens: TokenHasher,
        policy: AuthPolicy,
        clock: Clock = utcnow,
    ) -> None:
        self.uow = uow
        self.customers = customers
        self.admins = admins
        self.sessions = sessions
        self.limiter = limiter
        self.passwords = passwords
        self.tokens = tokens
        self.policy = policy
        self.clock = clock

    # --- Customers -------------------------------------------------------------------------

    async def login_customer(self, email: str, password: str, *, client_ip: str) -> IssuedTokens:
        subject = f"customer:{email.strip().lower()}"
        await self._ensure_not_locked(subject, client_ip)

        customer = await self.customers.get_by_email(email.strip())
        hashed = customer.password_hash if customer else None
        if customer is None or not await self.passwords.verify(hashed, password):
            await self._record_failure(subject, client_ip)
            raise UnauthenticatedError(INVALID_LOGIN, code="invalid_credentials")
        self._ensure_customer_access(customer)

        await self.limiter.reset(self._user_key(subject))
        if hashed is not None and self.passwords.needs_rehash(hashed):
            customer.password_hash = await self.passwords.hash(password)
        issued, _ = await self._start_session(customer_id=customer.id)
        await self.uow.commit()
        return issued

    async def set_customer_password(
        self,
        email: str,
        setup_code: str,
        new_password: str,
        *,
        client_ip: str,
    ) -> IssuedTokens:
        """First login (and after an admin reset): exchange the one-time setup code for a
        password of the customer's choosing. Rate-limited exactly like login."""
        validate_new_password(new_password)
        subject = f"customer:{email.strip().lower()}"
        await self._ensure_not_locked(subject, client_ip)

        now = self.clock()
        customer = await self.customers.get_by_email(email.strip())
        code_hash = None
        if (
            customer is not None
            and customer.setup_code_expires_at is not None
            and customer.setup_code_expires_at > now
        ):
            code_hash = customer.setup_code_hash
        if customer is None or not await self.passwords.verify(
            code_hash, normalize_setup_code(setup_code)
        ):
            await self._record_failure(subject, client_ip)
            raise UnauthenticatedError(INVALID_SETUP_CODE, code="invalid_setup_code")
        self._ensure_customer_access(customer)

        customer.password_hash = await self.passwords.hash(new_password)
        customer.setup_code_hash = None
        customer.setup_code_expires_at = None
        await self.limiter.reset(self._user_key(subject))
        issued, _ = await self._start_session(customer_id=customer.id)
        await self.uow.commit()
        return issued

    async def authenticate_customer(self, access_token: str) -> CustomerPrincipal:
        now = self.clock()
        found = await self.sessions.find_customer_session(self.tokens.hash(access_token), now)
        if found is None:
            raise UnauthenticatedError(INVALID_TOKEN, code="invalid_token")
        auth_session, customer = found
        await self._touch(auth_session, now)
        return CustomerPrincipal(
            customer_id=customer.id, session_id=auth_session.id, family_id=auth_session.family_id
        )

    # --- Admins ----------------------------------------------------------------------------

    async def login_admin(self, email: str, password: str, *, client_ip: str) -> IssuedTokens:
        subject = f"admin:{email.strip().lower()}"
        await self._ensure_not_locked(subject, client_ip)

        admin = await self.admins.get_by_email(email.strip())
        hashed = admin.password_hash if admin else None
        if admin is None or not await self.passwords.verify(hashed, password):
            await self._record_failure(subject, client_ip)
            raise UnauthenticatedError(INVALID_ADMIN_LOGIN, code="invalid_credentials")
        if not admin.is_active:
            raise AccessDeniedError(ACCOUNT_DISABLED, code="account_disabled")

        await self.limiter.reset(self._user_key(subject))
        if hashed is not None and self.passwords.needs_rehash(hashed):
            admin.password_hash = await self.passwords.hash(password)
        admin.last_login_at = self.clock()
        issued, _ = await self._start_session(admin_id=admin.id)
        await self.uow.commit()
        return issued

    async def authenticate_admin(self, access_token: str) -> AdminPrincipal:
        now = self.clock()
        found = await self.sessions.find_admin_session(self.tokens.hash(access_token), now)
        if found is None:
            raise UnauthenticatedError(INVALID_TOKEN, code="invalid_token")
        auth_session, admin = found
        await self._touch(auth_session, now)
        return AdminPrincipal(
            admin_id=admin.id,
            session_id=auth_session.id,
            family_id=auth_session.family_id,
            role=admin.role,
        )

    async def change_admin_password(
        self,
        principal: AdminPrincipal,
        *,
        current_password: str,
        new_password: str,
        client_ip: str,
    ) -> None:
        """Settings > Change password. Needs the current password; wrong tries count toward
        the same lockout as failed logins. Other devices are signed out; this one stays in."""
        admin = await self.admins.get(principal.admin_id)
        if admin is None or not admin.is_active:
            raise UnauthenticatedError(INVALID_TOKEN, code="invalid_token")
        subject = f"admin:{admin.email.strip().lower()}"
        await self._ensure_not_locked(subject, client_ip)
        if not await self.passwords.verify(admin.password_hash, current_password):
            await self._record_failure(subject, client_ip)
            # 422, not 401: the session is fine, only the typed password is wrong.
            raise InvalidInputError(WRONG_CURRENT_PASSWORD, code="wrong_password")
        validate_new_password(new_password)
        if await self.passwords.verify(admin.password_hash, new_password):
            raise InvalidInputError(SAME_PASSWORD, code="same_password")
        admin.password_hash = await self.passwords.hash(new_password)
        await self.sessions.revoke_all_for_admin(
            admin.id, self.clock(), keep_family_id=principal.family_id
        )
        await self.limiter.reset(self._user_key(subject))
        await self.uow.commit()
        log.info("admin.password_changed", admin_id=str(admin.id))

    async def get_admin_profile(self, admin_id: uuid.UUID) -> Admin:
        admin = await self.admins.get(admin_id)
        if admin is None:
            raise NotFoundError("Admin not found.")
        return admin

    # --- Shared ----------------------------------------------------------------------------

    async def refresh(self, refresh_token: str, *, kind: SessionKind) -> IssuedTokens:
        now = self.clock()
        current = await self.sessions.get_by_refresh_hash_for_update(
            self.tokens.hash(refresh_token)
        )
        if current is None or _kind_of(current) != kind:
            raise UnauthenticatedError(INVALID_SESSION, code="invalid_session")

        if current.replaced_by_id is not None:
            rotated_at = current.revoked_at or now
            if now - rotated_at > self.policy.refresh_reuse_grace:
                await self.sessions.revoke_family(current.family_id, now)
                await self.uow.commit()
                log.warning("auth.refresh_token_reused", family_id=str(current.family_id))
            raise UnauthenticatedError(INVALID_SESSION, code="invalid_session")

        if current.revoked_at is not None or current.expires_at <= now:
            raise UnauthenticatedError(INVALID_SESSION, code="invalid_session")
        if not await self._principal_is_active(current):
            raise UnauthenticatedError(INVALID_SESSION, code="invalid_session")

        issued, replacement = await self._start_session(
            customer_id=current.customer_id,
            admin_id=current.admin_id,
            family_id=current.family_id,
        )
        current.revoked_at = now
        current.replaced_by_id = replacement.id
        await self.uow.commit()
        return issued

    async def logout(self, family_id: uuid.UUID) -> None:
        """Ends this device's session: every token in its rotation family."""
        await self.sessions.revoke_family(family_id, self.clock())
        await self.uow.commit()

    # --- Internals -------------------------------------------------------------------------

    @staticmethod
    def _user_key(subject: str) -> str:
        return f"login:{subject}"

    @staticmethod
    def _ip_key(client_ip: str) -> str:
        return f"login-ip:{client_ip}"

    async def _ensure_not_locked(self, subject: str, client_ip: str) -> None:
        window = self.policy.lockout_window
        if await self.limiter.is_exceeded(
            self._user_key(subject), self.policy.max_failures_per_user, window
        ) or await self.limiter.is_exceeded(
            self._ip_key(client_ip), self.policy.max_failures_per_ip, window
        ):
            raise RateLimitedError(TOO_MANY_ATTEMPTS, code="too_many_attempts")

    async def _record_failure(self, subject: str, client_ip: str) -> None:
        window = self.policy.lockout_window
        await self.limiter.hit(self._user_key(subject), window)
        await self.limiter.hit(self._ip_key(client_ip), window)
        await self.uow.commit()  # the failure must count even though the request fails

    async def start_customer_session(self, customer: Customer) -> IssuedTokens:
        """Logs in a customer who just proved who they are another way (email code at sign-up).
        The caller commits."""
        self._ensure_customer_access(customer)
        issued, _ = await self._start_session(customer_id=customer.id)
        return issued

    def _ensure_customer_access(self, customer: Customer) -> None:
        status = access_status(customer, self.clock())
        if status == "deactivated":
            raise AccessDeniedError(ACCOUNT_DISABLED, code="account_disabled")
        if status == "trial_expired":
            raise AccessDeniedError(TRIAL_EXPIRED, code="trial_expired")

    async def _principal_is_active(self, auth_session: AuthSession) -> bool:
        """Refresh is refused once access ends, so a trial login stops working at trial end
        even though its refresh token would otherwise slide for 90 days."""
        if auth_session.customer_id is not None:
            customer = await self.customers.get(auth_session.customer_id)
            return customer is not None and has_access(customer, self.clock())
        if auth_session.admin_id is not None:
            admin = await self.admins.get(auth_session.admin_id)
            return admin is not None and admin.is_active
        return False

    async def _start_session(
        self,
        *,
        customer_id: uuid.UUID | None = None,
        admin_id: uuid.UUID | None = None,
        family_id: uuid.UUID | None = None,
    ) -> tuple[IssuedTokens, AuthSession]:
        now = self.clock()
        refresh_ttl = (
            self.policy.admin_refresh_ttl if admin_id else self.policy.customer_refresh_ttl
        )
        access_token, refresh_token = new_token(), new_token()
        auth_session = AuthSession(
            id=uuid7(),
            customer_id=customer_id,
            admin_id=admin_id,
            family_id=family_id or uuid7(),
            access_token_hash=self.tokens.hash(access_token),
            access_expires_at=now + self.policy.access_ttl,
            refresh_token_hash=self.tokens.hash(refresh_token),
            expires_at=now + refresh_ttl,
            created_at=now,
        )
        await self.sessions.add(auth_session)
        issued = IssuedTokens(
            access_token=access_token,
            refresh_token=refresh_token,
            access_expires_at=auth_session.access_expires_at,
            refresh_expires_at=auth_session.expires_at,
        )
        return issued, auth_session

    async def _touch(self, auth_session: AuthSession, now: datetime) -> None:
        """Record use at most every few minutes, not on every request."""
        last = auth_session.last_used_at
        if last is None or now - last > LAST_USED_RESOLUTION:
            auth_session.last_used_at = now
            await self.uow.commit()


def _kind_of(auth_session: AuthSession) -> SessionKind:
    return "admin" if auth_session.admin_id is not None else "customer"
