"""Self sign-up with email verification and a trial (changes BR-2 / FR-AUTH-1, 2026-10-25).

1. signup(email, phone, password): stores a pending sign-up and emails a 6-digit code.
2. verify(email, code, password): creates the customer, starts the trial, and logs them in.
3. An admin approves the account during or after the trial; unapproved accounts are blocked
   once the trial ends (app/modules/customers/access.py).

Safeguards:
- The answer to signup and resend is always the same, so they do not reveal which emails
  already have accounts (an existing account gets no code).
- Codes are stored as HMACs bound to the email, expire after a few minutes, and stop working
  after a few wrong tries; wrong tries are committed before the error so they always count.
- verify also needs the password given at sign-up. Otherwise someone could re-submit the
  sign-up for your email with their own password, and the code you enter from your own inbox
  would create the account with their password.
- Per-IP and per-email limits, and a resend cooldown.
"""

import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from uuid_utils.compat import uuid7

from app.core.clock import Clock, utcnow
from app.core.config import Settings
from app.core.exceptions import InvalidInputError, RateLimitedError, UnauthenticatedError
from app.core.logging import get_logger
from app.core.uow import UnitOfWork
from app.modules.auth.passwords import PasswordHasher
from app.modules.auth.service import AuthService, IssuedTokens, validate_new_password
from app.modules.auth.tokens import TokenHasher
from app.modules.customers.admin_service import normalize_phone
from app.modules.customers.models import Customer, PendingSignup
from app.modules.customers.repository import CustomerRepository, PendingSignupRepository
from app.modules.notifications.emails import signup_code_email
from app.modules.notifications.models import KIND_SIGNUP_CODE, OutboxMessage
from app.modules.notifications.repository import OutboxRepository
from app.modules.rate_limit.service import RateLimiter

log = get_logger(__name__)

HOUR = timedelta(hours=1)
INVALID_CODE = "The code is wrong or has expired. Request a new code if needed."
TOO_MANY_SIGNUPS = "Too many attempts. Please try again later."
MAX_EMAIL_LENGTH = 254


@dataclass(frozen=True)
class SignupPolicy:
    trial: timedelta
    code_ttl: timedelta
    max_attempts: int
    resend_cooldown: timedelta
    codes_per_email_per_hour: int
    signups_per_ip_per_hour: int
    test_code: str | None = None  # TEMPORARY: fixed code while no email account exists

    @classmethod
    def from_settings(cls, settings: Settings) -> "SignupPolicy":
        return cls(
            trial=timedelta(days=settings.trial_days),
            code_ttl=timedelta(minutes=settings.signup_code_ttl_minutes),
            max_attempts=settings.signup_code_max_attempts,
            resend_cooldown=timedelta(seconds=settings.signup_resend_cooldown_seconds),
            codes_per_email_per_hour=settings.signup_codes_per_email_per_hour,
            signups_per_ip_per_hour=settings.signups_per_ip_per_hour,
            test_code=settings.signup_test_code,
        )


def normalize_email(value: str) -> str:
    email = value.strip().lower()
    local, _, domain = email.partition("@")
    if not local or "." not in domain or len(email) > MAX_EMAIL_LENGTH or " " in email:
        raise InvalidInputError("Enter a valid email address.", code="invalid_email")
    # Company-email check (e.g. rejecting gmail.com) goes here once required; not enforced yet.
    return email


class SignupService:
    def __init__(
        self,
        *,
        uow: UnitOfWork,
        customers: CustomerRepository,
        pending: PendingSignupRepository,
        outbox: OutboxRepository,
        limiter: RateLimiter,
        passwords: PasswordHasher,
        tokens: TokenHasher,
        auth: AuthService,
        policy: SignupPolicy,
        clock: Clock = utcnow,
    ) -> None:
        self.uow = uow
        self.customers = customers
        self.pending = pending
        self.outbox = outbox
        self.limiter = limiter
        self.passwords = passwords
        self.tokens = tokens
        self.auth = auth
        self.policy = policy
        self.clock = clock

    def _new_code(self) -> str:
        if self.policy.test_code is not None:  # TEMPORARY test setting, never in prod
            log.warning("signup.test_code_in_use")
            return self.policy.test_code
        return _random_code()

    @property
    def code_ttl_seconds(self) -> int:
        return int(self.policy.code_ttl.total_seconds())

    async def signup(self, *, email: str, phone: str, password: str, client_ip: str) -> None:
        email = normalize_email(email)
        phone_e164 = normalize_phone(phone)
        validate_new_password(password)
        await self._count_ip(client_ip)
        await self._count_code_for(email)
        # Hash first on every path, so response time does not reveal existing accounts.
        password_hash = await self.passwords.hash(password)

        if await self.customers.get_by_email(email) is not None:
            await self.uow.commit()  # keep the counters; send nothing, answer as usual
            return

        now = self.clock()
        record = await self.pending.get_by_email(email)
        if record is not None and now - record.last_sent_at < self.policy.resend_cooldown:
            await self.uow.commit()  # a code was just sent; the client should wait
            return

        code = self._new_code()
        if record is None:
            record = PendingSignup(
                id=uuid7(),
                email=email,
                phone_e164=phone_e164,
                password_hash=password_hash,
                code_hash=self._hash(email, code),
                code_expires_at=now + self.policy.code_ttl,
                attempts=0,
                last_sent_at=now,
                created_at=now,
                updated_at=now,
            )
            if not await self.pending.add(record):
                await self.uow.commit()  # a parallel sign-up for this email won
                return
        else:
            # Signing up again replaces the details and the code; the old code stops working.
            record.phone_e164 = phone_e164
            record.password_hash = password_hash
            self._renew_code(record, code, now)
        await self._queue_code_email(email, code, now)
        await self.uow.commit()
        log.info("signup.code_sent", pending_id=str(record.id))

    async def resend(self, *, email: str, client_ip: str) -> None:
        """A new code for a pending sign-up. Answers the same whether or not one exists."""
        await self._count_ip(client_ip)
        try:
            email = normalize_email(email)
        except InvalidInputError:
            await self.uow.commit()
            return
        await self._count_code_for(email)
        now = self.clock()
        record = await self.pending.get_by_email(email)
        if record is None or now - record.last_sent_at < self.policy.resend_cooldown:
            await self.uow.commit()
            return
        code = self._new_code()
        self._renew_code(record, code, now)
        await self._queue_code_email(email, code, now)
        await self.uow.commit()

    async def verify(self, *, email: str, code: str, password: str) -> IssuedTokens:
        """Creates the customer (trial starts now) and returns a logged-in session."""
        now = self.clock()
        try:
            email = normalize_email(email)
        except InvalidInputError:
            raise UnauthenticatedError(INVALID_CODE, code="invalid_code") from None
        record = await self.pending.get_by_email(email)
        usable = (
            record is not None
            and record.code_expires_at > now
            and record.attempts < self.policy.max_attempts
        )
        code_ok = (
            usable
            and record is not None
            and hmac.compare_digest(record.code_hash, self._hash(email, "".join(code.split())))
        )
        # Always run the password check, so timing does not tell a right code from a wrong one.
        password_ok = await self.passwords.verify(
            record.password_hash if record else None, password
        )
        if record is None or not (code_ok and password_ok):
            if record is not None:
                record.attempts += 1
                record.updated_at = now
                await self.uow.commit()  # the failed try must count even though we raise
            raise UnauthenticatedError(INVALID_CODE, code="invalid_code")

        customer = Customer(
            id=uuid7(),
            email=email,
            phone_e164=record.phone_e164,
            password_hash=record.password_hash,
            email_verified_at=now,
            trial_ends_at=now + self.policy.trial,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        await self.customers.add(customer)  # 409 email_taken if created meanwhile
        await self.pending.delete(record)
        issued = await self.auth.start_customer_session(customer)
        await self.uow.commit()
        log.info("signup.verified", customer_id=str(customer.id))
        return issued

    # --- Helpers ----------------------------------------------------------------------------

    def _hash(self, email: str, code: str) -> str:
        return self.tokens.hash(f"signup:{email}:{code}")

    def _renew_code(self, record: PendingSignup, code: str, now: datetime) -> None:
        record.code_hash = self._hash(record.email, code)
        record.code_expires_at = now + self.policy.code_ttl
        record.attempts = 0
        record.last_sent_at = now
        record.updated_at = now

    async def _queue_code_email(self, email: str, code: str, now: datetime) -> None:
        payload = signup_code_email(
            to=email, code=code, valid_minutes=int(self.policy.code_ttl.total_seconds() // 60)
        )
        await self.outbox.add_all(
            [
                OutboxMessage(
                    id=uuid7(),
                    channel="email",
                    kind=KIND_SIGNUP_CODE,
                    quote_id=None,
                    payload=payload,
                    status="pending",
                    attempts=0,
                    next_attempt_at=now,
                    created_at=now,
                )
            ]
        )

    async def _count_ip(self, client_ip: str) -> None:
        count = await self.limiter.hit(f"signup-ip:{client_ip}", HOUR)
        if count > self.policy.signups_per_ip_per_hour:
            raise RateLimitedError(TOO_MANY_SIGNUPS, code="too_many_attempts")

    async def _count_code_for(self, email: str) -> None:
        count = await self.limiter.hit(f"signup-code:{email}", HOUR)
        if count > self.policy.codes_per_email_per_hour:
            raise RateLimitedError(TOO_MANY_SIGNUPS, code="too_many_attempts")


def _random_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"
