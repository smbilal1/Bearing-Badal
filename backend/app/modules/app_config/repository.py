from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.app_config.models import AppSetting


class AppSettingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_value(self, key: str) -> Any | None:
        stmt = select(AppSetting.value).where(AppSetting.key == key)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def set_value(self, key: str, value: Any) -> None:
        stmt = insert(AppSetting).values(key=key, value=value)
        stmt = stmt.on_conflict_do_update(
            index_elements=[AppSetting.key],
            set_={"value": stmt.excluded.value, "updated_at": func.now()},
        )
        await self.session.execute(stmt)
