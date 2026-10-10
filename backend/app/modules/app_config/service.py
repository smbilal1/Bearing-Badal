"""Runtime app configuration, e.g. the minimum mobile app version (NFR-10 force update)."""

import re

from app.core.exceptions import InvalidInputError
from app.core.uow import UnitOfWork
from app.modules.app_config.repository import AppSettingRepository

MIN_MOBILE_VERSION_KEY = "min_mobile_version"
VERSION_PATTERN = re.compile(r"^\d{1,4}\.\d{1,4}\.\d{1,4}$")


class AppConfigService:
    def __init__(self, *, uow: UnitOfWork, settings: AppSettingRepository) -> None:
        self.uow = uow
        self.settings = settings

    async def min_mobile_version(self) -> str | None:
        """None until an admin sets it: no forced update."""
        value = await self.settings.get_value(MIN_MOBILE_VERSION_KEY)
        return value if isinstance(value, str) else None

    async def set_min_mobile_version(self, version: str) -> str:
        version = version.strip()
        if not VERSION_PATTERN.match(version):
            raise InvalidInputError("Version must look like 1.4.0.", code="invalid_version")
        await self.settings.set_value(MIN_MOBILE_VERSION_KEY, version)
        await self.uow.commit()
        return version
