"""Admin account management. In B2 only used by the bootstrap CLI (app/cli.py)."""

from uuid_utils.compat import uuid7

from app.core.clock import Clock, utcnow
from app.core.exceptions import InvalidInputError
from app.core.uow import UnitOfWork
from app.modules.auth.models import ADMIN_ROLES, Admin
from app.modules.auth.passwords import PasswordHasher
from app.modules.auth.repository import AdminRepository
from app.modules.auth.service import validate_new_password


class AdminAccountService:
    def __init__(
        self,
        *,
        uow: UnitOfWork,
        admins: AdminRepository,
        passwords: PasswordHasher,
        clock: Clock = utcnow,
    ) -> None:
        self.uow = uow
        self.admins = admins
        self.passwords = passwords
        self.clock = clock

    async def create(self, *, email: str, full_name: str, password: str, role: str) -> Admin:
        if role not in ADMIN_ROLES:
            raise InvalidInputError(f"Role must be one of: {', '.join(ADMIN_ROLES)}.")
        email = email.strip().lower()
        if "@" not in email or not full_name.strip():
            raise InvalidInputError("A valid email and full name are required.")
        validate_new_password(password)
        now = self.clock()
        admin = Admin(
            id=uuid7(),
            email=email,
            full_name=full_name.strip(),
            password_hash=await self.passwords.hash(password),
            role=role,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        await self.admins.add(admin)
        await self.uow.commit()
        return admin
