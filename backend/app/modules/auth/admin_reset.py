"""Admin "forgot password": an emailed one-time link to choose a new password.

1. request_reset(email): if an active admin has this email, emails them a link to
   {admin_portal_url}/reset-password?token=... The answer is the same either way, so the
   endpoint does not reveal which emails are admins.
2. reset_password(token, new_password): sets the new password, closes every open link for that
   admin and signs them out everywhere (a stolen session ends with the password change).

Safeguards:
- The token is 256 random bits; only its HMAC is stored, so a database leak gives no usable link.
- A link works once, expires after ADMIN_PASSWORD_RESET_TTL_MINUTES, and requesting a new link
  closes the older ones.
- Per-email and per-IP hourly limits. Past the per-email limit nothing more is sent, silently;
  past the per-IP limit the request is refused (that reveals nothing about any account).
"""

from dataclasses import dataclass
from datetime import timedelta

from uuid_utils.compat import uuid7

from app.core.clock import Clock, utcnow
from app.core.config import Settings
from app.core.exceptions import InvalidInputError, RateLimitedError
from app.core.logging import get_logger
from app.core.uow import UnitOfWork
from app.modules.auth.models import AdminPasswordReset
from app.modules.auth.passwords import PasswordHasher
from app.modules.auth.repository import (
    AdminPasswordResetRepository,
    AdminRepository,
    AuthSessionRepository,
)
from app.modules.auth.service import validate_new_password
from app.modules.auth.tokens import TokenHasher, new_token
from app.modules.notifications.emails import admin_password_reset_email
from app.modules.notifications.models import KIND_ADMIN_PASSWORD_RESET, OutboxMessage
from app.modules.notifications.repository import OutboxRepository
from app.modules.rate_limit.service import RateLimiter

log = get_logger(__name__)

HOUR = timedelta(hours=1)
INVALID_RESET_LINK = "This reset link is invalid or has expired. Please request a new one."
TOO_MANY_RESETS = "Too many attempts. Please try again later."
MAX_EMAIL_LENGTH = 254


@dataclass(frozen=True)
class AdminResetPolicy:
    portal_url: str
    link_ttl: timedelta
    per_email_per_hour: int
    per_ip_per_hour: int

    @classmethod
    def from_settings(cls, settings: Settings) -> "AdminResetPolicy":
        return cls(
            portal_url=settings.admin_portal_url,
            link_ttl=timedelta(minutes=settings.admin_password_reset_ttl_minutes),
            per_email_per_hour=settings.admin_password_resets_per_email_per_hour,
            per_ip_per_hour=settings.admin_password_resets_per_ip_per_hour,
        )


class AdminPasswordResetService:
    def __init__(
        self,
        *,
        uow: UnitOfWork,
        admins: AdminRepository,
        resets: AdminPasswordResetRepository,
        sessions: AuthSessionRepository,
        outbox: OutboxRepository,
        limiter: RateLimiter,
        passwords: PasswordHasher,
        tokens: TokenHasher,
        policy: AdminResetPolicy,
        clock: Clock = utcnow,
    ) -> None:
        self.uow = uow
        self.admins = admins
        self.resets = resets
        self.sessions = sessions
        self.outbox = outbox
        self.limiter = limiter
        self.passwords = passwords
        self.tokens = tokens
        self.policy = policy
        self.clock = clock

    async def request_reset(self, *, email: str, client_ip: str) -> None:
        """Emails a reset link if an active admin has this email. Same answer either way."""
        if (
            await self.limiter.hit(f"admin-reset-ip:{client_ip}", HOUR)
            > self.policy.per_ip_per_hour
        ):
            await self.uow.commit()
            raise RateLimitedError(TOO_MANY_RESETS, code="too_many_attempts")
        email = email.strip().lower()
        if not email or len(email) > MAX_EMAIL_LENGTH:
            await self.uow.commit()
            return
        sent = await self.limiter.hit(f"admin-reset-email:{email}", HOUR)
        admin = await self.admins.get_by_email(email)
        if admin is None or not admin.is_active or sent > self.policy.per_email_per_hour:
            await self.uow.commit()  # keep the counters; send nothing, answer as usual
            return

        now = self.clock()
        await self.resets.close_open_for_admin(admin.id, now)
        token = new_token()
        await self.resets.add(
            AdminPasswordReset(
                id=uuid7(),
                admin_id=admin.id,
                token_hash=self.tokens.hash(token),
                expires_at=now + self.policy.link_ttl,
                requested_ip=client_ip,
                created_at=now,
            )
        )
        link = f"{self.policy.portal_url}/reset-password?token={token}"
        payload = admin_password_reset_email(
            to=admin.email,
            name=admin.full_name,
            link=link,
            valid_minutes=int(self.policy.link_ttl.total_seconds() // 60),
        )
        await self.outbox.add_all(
            [
                OutboxMessage(
                    id=uuid7(),
                    channel="email",
                    kind=KIND_ADMIN_PASSWORD_RESET,
                    quote_id=None,
                    payload=payload,
                    status="pending",
                    attempts=0,
                    next_attempt_at=now,
                    created_at=now,
                )
            ]
        )
        await self.uow.commit()
        log.info("admin.password_reset_requested", admin_id=str(admin.id))

    async def reset_password(self, *, token: str, new_password: str) -> None:
        """Sets the new password from a valid link and signs the admin out everywhere."""
        validate_new_password(new_password)
        now = self.clock()
        reset = await self.resets.get_by_token_hash_for_update(self.tokens.hash(token))
        if reset is None or reset.used_at is not None or reset.expires_at <= now:
            raise InvalidInputError(INVALID_RESET_LINK, code="invalid_reset_link")
        admin = await self.admins.get(reset.admin_id)
        if admin is None or not admin.is_active:
            raise InvalidInputError(INVALID_RESET_LINK, code="invalid_reset_link")

        admin.password_hash = await self.passwords.hash(new_password)
        await self.resets.close_open_for_admin(admin.id, now)  # this link and any other
        await self.sessions.revoke_all_for_admin(admin.id, now)
        # A forgotten password often follows failed logins: lift the account lockout.
        await self.limiter.reset(f"login:admin:{admin.email.strip().lower()}")
        await self.uow.commit()
        log.info("admin.password_reset_done", admin_id=str(admin.id))
