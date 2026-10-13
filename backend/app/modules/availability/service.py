"""Availability checks (FR-AV-1..6). Answers only 'available or not' for a quantity (BR-1).

Anti-probing (FR-AV-4): repeated checks could binary-search the real stock, so each customer
gets a daily budget per option and overall. The quote-time re-check (FR-Q-2) goes through the
same budget, so quote requests cannot be used to probe either. Every check is recorded.
"""

import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Literal

from app.core.clock import Clock, utcnow
from app.core.config import Settings
from app.core.exceptions import InvalidInputError, NotFoundError, RateLimitedError
from app.core.logging import get_logger
from app.core.uow import UnitOfWork
from app.modules.availability.repository import AvailabilityRepository
from app.modules.catalog.repository import CatalogRepository, OrderableOption
from app.modules.rate_limit.service import RateLimiter

log = get_logger(__name__)

type Channel = Literal["app", "whatsapp"]
type CheckSource = Literal["check", "quote"]

DAY = timedelta(days=1)
LIMIT_REACHED = (
    "You have reached today's limit for availability checks. "
    "Please try again tomorrow or contact us."
)


@dataclass(frozen=True)
class AvailabilityPolicy:
    max_quantity: int
    checks_per_option_per_day: int
    checks_per_day: int

    @classmethod
    def from_settings(cls, settings: Settings) -> "AvailabilityPolicy":
        return cls(
            max_quantity=settings.availability_max_qty,
            checks_per_option_per_day=settings.availability_checks_per_option_per_day,
            checks_per_day=settings.availability_checks_per_day,
        )


class AvailabilityService:
    def __init__(
        self,
        *,
        uow: UnitOfWork,
        catalog: CatalogRepository,
        availability: AvailabilityRepository,
        limiter: RateLimiter,
        policy: AvailabilityPolicy,
        clock: Clock = utcnow,
    ) -> None:
        self.uow = uow
        self.catalog = catalog
        self.availability = availability
        self.limiter = limiter
        self.policy = policy
        self.clock = clock

    def validate_quantity(self, quantity: int) -> int:
        """FR-AV-3: a whole number from 1 to a fixed upper bound (unrelated to stock)."""
        if isinstance(quantity, bool) or not isinstance(quantity, int):
            raise InvalidInputError("Quantity must be a whole number.", code="invalid_quantity")
        if not 1 <= quantity <= self.policy.max_quantity:
            raise InvalidInputError(
                f"Quantity must be between 1 and {self.policy.max_quantity}.",
                code="invalid_quantity",
            )
        return quantity

    async def get_orderable_option(self, option_id: uuid.UUID) -> OrderableOption:
        option = await self.catalog.get_orderable_option(option_id)
        if option is None:
            raise NotFoundError("This option is not available.", code="option_not_found")
        return option

    async def check(
        self, *, customer_id: uuid.UUID, option_id: uuid.UUID, quantity: int, channel: Channel
    ) -> bool:
        """The customer-facing check: returns only whether the quantity is available."""
        quantity = self.validate_quantity(quantity)
        option = await self.get_orderable_option(option_id)
        available = await self.evaluate(
            customer_id=customer_id,
            option_id=option.option_id,
            quantity=quantity,
            channel=channel,
            source="check",
        )
        await self.uow.commit()
        return available

    async def evaluate(
        self,
        *,
        customer_id: uuid.UUID,
        option_id: uuid.UUID,
        quantity: int,
        channel: Channel,
        source: CheckSource,
    ) -> bool:
        """Counts the check against the budgets, compares and records it. Does not commit: the
        caller owns the transaction (QuoteService runs this inside quote creation).

        Raises RateLimitedError before reading stock once a budget is used up. The counters
        are incremented atomically and compared with the returned count, so concurrent
        requests cannot slip past the limit.
        """
        per_option = await self.limiter.hit(f"avail:cust:{customer_id}:opt:{option_id}", DAY)
        overall = await self.limiter.hit(f"avail:cust:{customer_id}", DAY)
        if (
            per_option > self.policy.checks_per_option_per_day
            or overall > self.policy.checks_per_day
        ):
            # Logged for admin review (FR-AV-4); no quantity or stock in the log.
            log.warning(
                "availability.limit_reached",
                customer_id=str(customer_id),
                option_id=str(option_id),
                source=source,
            )
            raise RateLimitedError(LIMIT_REACHED, code="availability_limit_reached")

        available = await self.availability.has_stock(option_id, quantity)
        await self.availability.record_check(
            customer_id=customer_id,
            option_id=option_id,
            quantity=quantity,
            is_available=available,
            channel=channel,
            source=source,
            now=self.clock(),
        )
        return available
