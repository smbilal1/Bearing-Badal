"""Stock comparison and the availability-check log (FR-AV-1, FR-AV-5).

One of the few modules allowed to read option_stock (BR-1). The stock value never reaches
Python: Postgres compares it with the requested quantity and returns only a boolean. A missing
stock row means 'not available', never an error.
"""

import uuid
from datetime import datetime

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.availability.models import AvailabilityCheck
from app.modules.catalog.stock_models import OptionStock


class AvailabilityRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def has_stock(self, option_id: uuid.UUID, quantity: int) -> bool:
        stmt = select(
            exists().where(OptionStock.option_id == option_id, OptionStock.qty >= quantity)
        )
        return bool((await self.session.execute(stmt)).scalar_one())

    async def record_check(
        self,
        *,
        customer_id: uuid.UUID,
        option_id: uuid.UUID,
        quantity: int,
        is_available: bool,
        channel: str,
        source: str,
        now: datetime,
    ) -> None:
        self.session.add(
            AvailabilityCheck(
                customer_id=customer_id,
                option_id=option_id,
                quantity=quantity,
                is_available=is_available,
                channel=channel,
                source=source,
                created_at=now,
            )
        )
