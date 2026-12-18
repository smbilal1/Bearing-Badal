import uuid
from datetime import datetime

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError
from app.modules.auth.models import Admin, AdminPasswordReset, AuthSession
from app.modules.customers.access import has_access_clause
from app.modules.customers.models import Customer


class AdminRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, admin_id: uuid.UUID) -> Admin | None:
        return await self.session.get(Admin, admin_id)

    async def get_by_email(self, email: str) -> Admin | None:
        stmt = select(Admin).where(Admin.email == email)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def add(self, admin: Admin) -> None:
        try:
            async with self.session.begin_nested():
                self.session.add(admin)
        except IntegrityError as exc:
            raise ConflictError(
                "An admin with this email already exists.", code="email_taken"
            ) from exc


class AuthSessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, auth_session: AuthSession) -> None:
        self.session.add(auth_session)
        await self.session.flush()

    async def find_customer_session(
        self, access_token_hash: str, now: datetime
    ) -> tuple[AuthSession, Customer] | None:
        """A live session of a customer who has access right now (active, and approved or in
        the trial): deactivation and trial expiry apply on the next request even if a session
        was not revoked (FR-AUTH-2)."""
        stmt = (
            select(AuthSession, Customer)
            .join(Customer, AuthSession.customer_id == Customer.id)
            .where(
                AuthSession.access_token_hash == access_token_hash,
                AuthSession.revoked_at.is_(None),
                AuthSession.access_expires_at > now,
                has_access_clause(now),
            )
        )
        row = (await self.session.execute(stmt)).first()
        return (row[0], row[1]) if row else None

    async def find_admin_session(
        self, access_token_hash: str, now: datetime
    ) -> tuple[AuthSession, Admin] | None:
        stmt = (
            select(AuthSession, Admin)
            .join(Admin, AuthSession.admin_id == Admin.id)
            .where(
                AuthSession.access_token_hash == access_token_hash,
                AuthSession.revoked_at.is_(None),
                AuthSession.access_expires_at > now,
                Admin.is_active.is_(True),
            )
        )
        row = (await self.session.execute(stmt)).first()
        return (row[0], row[1]) if row else None

    async def get_by_refresh_hash_for_update(self, refresh_token_hash: str) -> AuthSession | None:
        """Row-locked, so two concurrent refreshes with the same token are serialised."""
        stmt = (
            select(AuthSession)
            .where(AuthSession.refresh_token_hash == refresh_token_hash)
            .with_for_update()
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def revoke_family(self, family_id: uuid.UUID, now: datetime) -> None:
        await self.session.execute(
            update(AuthSession)
            .where(AuthSession.family_id == family_id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )

    async def revoke_all_for_admin(
        self, admin_id: uuid.UUID, now: datetime, *, keep_family_id: uuid.UUID | None = None
    ) -> None:
        """Signs the admin out everywhere, except the session family keep_family_id (the
        device that just changed the password)."""
        stmt = update(AuthSession).where(
            AuthSession.admin_id == admin_id, AuthSession.revoked_at.is_(None)
        )
        if keep_family_id is not None:
            stmt = stmt.where(AuthSession.family_id != keep_family_id)
        await self.session.execute(stmt.values(revoked_at=now))

    async def revoke_all_for_customer(self, customer_id: uuid.UUID, now: datetime) -> None:
        await self.session.execute(
            update(AuthSession)
            .where(AuthSession.customer_id == customer_id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )


class AdminPasswordResetRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, reset: AdminPasswordReset) -> None:
        self.session.add(reset)
        await self.session.flush()

    async def get_by_token_hash_for_update(self, token_hash: str) -> AdminPasswordReset | None:
        """Row-locked, so the same link used twice at once changes the password only once."""
        stmt = (
            select(AdminPasswordReset)
            .where(AdminPasswordReset.token_hash == token_hash)
            .with_for_update()
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def close_open_for_admin(self, admin_id: uuid.UUID, now: datetime) -> None:
        """Older links stop working: only the newest emailed link is valid."""
        await self.session.execute(
            update(AdminPasswordReset)
            .where(AdminPasswordReset.admin_id == admin_id, AdminPasswordReset.used_at.is_(None))
            .values(used_at=now)
        )

    async def purge_expired(self, before: datetime) -> int:
        result = await self.session.execute(
            delete(AdminPasswordReset).where(AdminPasswordReset.expires_at < before)
        )
        return int(getattr(result, "rowcount", 0) or 0)
