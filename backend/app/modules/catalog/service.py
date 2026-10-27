"""Customer catalog: search and bearing detail (FR-CAT-1..5, FR-CAT-7).

Channel-agnostic (ARCHITECTURE.md §4.7): the app router and, from B5, the WhatsApp bot both
call it. Customer-safe: only active rows, never stock (BR-1).
"""

import uuid
from dataclasses import dataclass

from app.core.exceptions import NotFoundError
from app.modules.catalog.models import Bearing, Brand
from app.modules.catalog.normalize import normalize_city
from app.modules.catalog.repository import (
    CatalogRepository,
    ListingFilters,
    ListingRow,
    OptionRow,
)

MAX_PAGE_SIZE = 50
MAX_TERM_LENGTH = 100


@dataclass(frozen=True)
class BearingWithOptions:
    bearing: Bearing
    options: list[OptionRow]


@dataclass(frozen=True)
class SearchResult:
    items: list[ListingRow]
    total: int
    filters: ListingFilters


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
        city: str | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> SearchResult:
        """One result per active option (one card per bearing and brand), with the brand and
        city choices for this search (changed 2026-10-27; previously grouped by bearing)."""
        term = (q or "").strip()[:MAX_TERM_LENGTH] or None
        clean_city = normalize_city(city)
        items, total = await self.catalog.search_listings(
            q=term,
            brand_id=brand_id,
            city=clean_city,
            offset=max(offset, 0),
            limit=min(max(limit, 1), MAX_PAGE_SIZE),
        )
        filters = await self.catalog.listing_filters(q=term, brand_id=brand_id, city=clean_city)
        return SearchResult(items=items, total=total, filters=filters)

    async def get_bearing(self, bearing_id: uuid.UUID) -> BearingWithOptions:
        """An active bearing with all its active options; 404 if hidden or without options."""
        bearing = await self.catalog.get_bearing(bearing_id)
        if bearing is None or not bearing.is_active:
            raise NotFoundError("Bearing not found.", code="bearing_not_found")
        options = await self.catalog.options_for_bearings([bearing.id], active_only=True)
        if not options:
            raise NotFoundError("Bearing not found.", code="bearing_not_found")
        return BearingWithOptions(bearing, options)
