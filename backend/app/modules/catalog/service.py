"""Customer catalog: search and bearing detail (FR-CAT-1..5, FR-CAT-7).

Channel-agnostic (ARCHITECTURE.md §4.7): the app router and, from B5, the WhatsApp bot both
call it. Customer-safe: only active rows, never stock (BR-1).
"""

import uuid
from dataclasses import dataclass

from app.core.exceptions import NotFoundError
from app.modules.catalog.models import Bearing, Brand
from app.modules.catalog.repository import CatalogRepository, OptionRow

MAX_PAGE_SIZE = 50
MAX_TERM_LENGTH = 100


@dataclass(frozen=True)
class BearingWithOptions:
    bearing: Bearing
    options: list[OptionRow]


class CatalogService:
    def __init__(self, *, catalog: CatalogRepository) -> None:
        self.catalog = catalog

    async def brands(self) -> list[Brand]:
        """The brands a customer can filter by: active, with at least one orderable option."""
        return await self.catalog.list_brands_with_options()

    async def search(
        self,
        *,
        q: str | None = None,
        brand_id: uuid.UUID | None = None,
        supplier_id: uuid.UUID | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[BearingWithOptions], int]:
        """Matching bearings with their active options grouped under them. With a brand or
        supplier filter, only the options that match it are listed."""
        term = (q or "").strip()[:MAX_TERM_LENGTH] or None
        bearings, total = await self.catalog.search_bearings(
            q=term,
            brand_id=brand_id,
            supplier_id=supplier_id,
            active_only=True,
            offset=max(offset, 0),
            limit=min(max(limit, 1), MAX_PAGE_SIZE),
        )
        options = await self.catalog.options_for_bearings(
            [b.id for b in bearings],
            active_only=True,
            brand_id=brand_id,
            supplier_id=supplier_id,
        )
        by_bearing: dict[uuid.UUID, list[OptionRow]] = {b.id: [] for b in bearings}
        for row in options:
            by_bearing[row.option.bearing_id].append(row)
        return [BearingWithOptions(b, by_bearing[b.id]) for b in bearings], total

    async def get_bearing(self, bearing_id: uuid.UUID) -> BearingWithOptions:
        """An active bearing with all its active options; 404 if hidden or without options."""
        bearing = await self.catalog.get_bearing(bearing_id)
        if bearing is None or not bearing.is_active:
            raise NotFoundError("Bearing not found.", code="bearing_not_found")
        options = await self.catalog.options_for_bearings([bearing.id], active_only=True)
        if not options:
            raise NotFoundError("Bearing not found.", code="bearing_not_found")
        return BearingWithOptions(bearing, options)
