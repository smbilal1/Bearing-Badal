"""Catalog reads and search (DATABASE.md §4, FR-CAT-1/2/5/6/7).

Customer-safe: this module never imports or joins option_stock (BR-1; enforced by an
import-linter contract). Admin code reuses the same search with active_only=False.

Options may have no supplier (changed 2026-11-25), so suppliers are always outer-joined and
"orderable" means: no supplier, or an active one.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import ColumnElement, Select, Text, case, cast, func, literal, or_, select, union
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.like import contains_pattern, prefix_pattern
from app.db.paging import fetch_page
from app.modules.catalog.models import Bearing, BearingOption, Brand
from app.modules.catalog.normalize import normalize_bearing_number
from app.modules.suppliers.models import Supplier

# pg_trgm needs a few characters to say anything useful; shorter terms use prefix match only.
TRIGRAM_MIN_LENGTH = 3


@dataclass(frozen=True)
class OptionRow:
    option: BearingOption
    brand_name: str
    supplier_name: str | None


@dataclass(frozen=True)
class OrderableOption:
    """An option a customer may check and quote right now, with the names quotes snapshot."""

    option_id: uuid.UUID
    supplier_id: uuid.UUID | None
    bearing_number: str
    brand_name: str
    supplier_name: str | None
    type: str | None
    city: str | None = None


@dataclass(frozen=True)
class ListingRow:
    """One customer search result: one active option, shown as its own card."""

    option: BearingOption
    bearing_number: str
    bearing_description: str | None
    brand_name: str


@dataclass(frozen=True)
class ListingFilters:
    """The choices the customer's filters can offer for a search (FR-CAT-4)."""

    brands: list[tuple[uuid.UUID, str]]
    cities: list[str]


def _supplier_ok() -> ColumnElement[bool]:
    """No supplier, or an active one (Supplier must be outer-joined)."""
    return or_(BearingOption.supplier_id.is_(None), Supplier.is_active.is_(True))


def _orderable() -> list[ColumnElement[bool]]:
    """The option and its bearing, brand and supplier (if any) are all active (FR-CAT-7)."""
    return [
        BearingOption.is_active.is_(True),
        Bearing.is_active.is_(True),
        Brand.is_active.is_(True),
        _supplier_ok(),
    ]


def _listing_select(*columns: Any) -> Select[Any]:
    return (
        select(*columns)
        .select_from(BearingOption)
        .join(Bearing, Bearing.id == BearingOption.bearing_id)
        .join(Brand, Brand.id == BearingOption.brand_id)
        .outerjoin(Supplier, Supplier.id == BearingOption.supplier_id)
    )


def _listing_match(term: str) -> tuple[ColumnElement[bool], list[Any]]:
    """Customer search on one option: its bearing number (prefix or trigram similarity) or
    its own brand name. Never the supplier (suppliers are internal, changed 2026-10-27).

    Returns the condition and the ranking: exact number, then prefix, then the rest."""
    brand_match = cast(Brand.name, Text).ilike(contains_pattern(term))
    norm = normalize_bearing_number(term)
    if not norm:
        return brand_match, [literal(2)]
    prefix = prefix_pattern(norm)
    numbers: list[Select[tuple[uuid.UUID]]] = [
        select(Bearing.id).where(Bearing.number_normalized.like(prefix))
    ]
    if len(norm) >= TRIGRAM_MIN_LENGTH:
        numbers.append(select(Bearing.id).where(Bearing.number_normalized.op("%")(norm)))
    condition = or_(BearingOption.bearing_id.in_(union(*numbers)), brand_match)
    ranking = [
        case(
            (Bearing.number_normalized == norm, 0),
            (Bearing.number_normalized.like(prefix), 1),
            else_=2,
        ),
        func.similarity(Bearing.number_normalized, norm).desc(),
    ]
    return condition, ranking


def _bearing_ids_with_options(*conditions: ColumnElement[bool]) -> Select[tuple[uuid.UUID]]:
    """Uncorrelated, so Postgres can hash it once instead of re-running it per bearing."""
    return (
        select(BearingOption.bearing_id)
        .join(Brand, Brand.id == BearingOption.brand_id)
        .outerjoin(Supplier, Supplier.id == BearingOption.supplier_id)
        .where(*conditions)
    )


class CatalogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def search_bearings(
        self,
        *,
        q: str | None,
        brand_id: uuid.UUID | None = None,
        supplier_id: uuid.UUID | None = None,
        active_only: bool,
        is_active: bool | None = None,
        offset: int,
        limit: int,
    ) -> tuple[list[Bearing], int]:
        """Bearings matching a number (prefix first, then trigram similarity) or a brand or
        supplier name, ordered exact > prefix > similarity, then by number and id.

        active_only=True is the customer view: the bearing and at least one matching option,
        with its brand and supplier, are all active (FR-CAT-7).
        """
        option_filters: list[ColumnElement[bool]] = []
        if active_only:
            option_filters += [
                BearingOption.is_active.is_(True),
                Brand.is_active.is_(True),
                _supplier_ok(),
            ]
        if brand_id is not None:
            option_filters.append(BearingOption.brand_id == brand_id)
        if supplier_id is not None:
            option_filters.append(BearingOption.supplier_id == supplier_id)

        conditions: list[ColumnElement[bool]] = []
        if active_only:
            conditions.append(Bearing.is_active.is_(True))
        if is_active is not None:
            conditions.append(Bearing.is_active.is_(is_active))
        if option_filters:
            conditions.append(Bearing.id.in_(_bearing_ids_with_options(*option_filters)))

        order_by: list[Any] = []
        term = (q or "").strip()
        if term:
            norm = normalize_bearing_number(term)
            name_pattern = contains_pattern(term)
            # A UNION of matching ids rather than one OR: each branch can use its own index
            # (text_pattern_ops, trigram GIN), which an OR with a subquery branch cannot.
            matches: list[Select[tuple[uuid.UUID]]] = [
                _bearing_ids_with_options(
                    *option_filters,
                    or_(
                        cast(Brand.name, Text).ilike(name_pattern),
                        cast(Supplier.name, Text).ilike(name_pattern),
                    ),
                )
            ]
            if norm:
                prefix = prefix_pattern(norm)
                matches.append(select(Bearing.id).where(Bearing.number_normalized.like(prefix)))
                if len(norm) >= TRIGRAM_MIN_LENGTH:
                    matches.append(
                        select(Bearing.id).where(Bearing.number_normalized.op("%")(norm))
                    )
                order_by += [
                    case(
                        (Bearing.number_normalized == norm, 0),
                        (Bearing.number_normalized.like(prefix), 1),
                        else_=2,
                    ),
                    func.similarity(Bearing.number_normalized, norm).desc(),
                ]
            else:
                order_by.append(literal(2))
            conditions.append(Bearing.id.in_(union(*matches)))
        order_by += [Bearing.number_normalized, Bearing.id]

        rows, total = await fetch_page(
            self.session,
            select(Bearing).where(*conditions).order_by(*order_by),
            select(func.count()).select_from(Bearing).where(*conditions),
            offset=offset,
            limit=limit,
        )
        return [row[0] for row in rows], total

    async def get_bearing(self, bearing_id: uuid.UUID) -> Bearing | None:
        return await self.session.get(Bearing, bearing_id)

    # --- Customer search: one card per option ------------------------------------------------

    async def search_listings(
        self,
        *,
        q: str | None,
        brand_id: uuid.UUID | None,
        city: str | None,
        offset: int,
        limit: int,
    ) -> tuple[list[ListingRow], int]:
        """Active options matching the search, each its own result (one card per bearing and
        brand), ordered exact > prefix > similar number, then number, brand, type."""
        conditions = _orderable()
        ranking: list[Any] = []
        term, term_brand = await self._split_brand((q or "").strip())
        if term:
            condition, ranking = _listing_match(term)
            conditions.append(condition)
        if term_brand is not None:
            conditions.append(BearingOption.brand_id == term_brand)
        if brand_id is not None:
            conditions.append(BearingOption.brand_id == brand_id)
        if city is not None:
            conditions.append(BearingOption.city == city)  # citext: ignores case

        total = (
            await self.session.execute(_listing_select(func.count()).where(*conditions))
        ).scalar_one()
        stmt = (
            _listing_select(BearingOption, Bearing.number, Bearing.description, Brand.name)
            .where(*conditions)
            .order_by(
                *ranking,
                Bearing.number_normalized,
                Brand.name,
                BearingOption.type.nulls_first(),
                BearingOption.id,
            )
            .offset(offset)
            .limit(limit)
        )
        rows = (await self.session.execute(stmt)).all()
        return [
            ListingRow(option=o, bearing_number=n, bearing_description=d, brand_name=b)
            for o, n, d, b in rows
        ], total

    async def listing_filters(
        self, *, q: str | None, brand_id: uuid.UUID | None, city: str | None
    ) -> ListingFilters:
        """The brands and cities among the search results. Each list ignores its own filter,
        so choosing a brand still offers the other brands (and likewise for cities)."""
        base = _orderable()
        term, term_brand = await self._split_brand((q or "").strip())
        if term:
            base.append(_listing_match(term)[0])
        if term_brand is not None:
            base.append(BearingOption.brand_id == term_brand)

        brand_conditions = list(base)
        if city is not None:
            brand_conditions.append(BearingOption.city == city)
        brands = await self.session.execute(
            _listing_select(Brand.id, Brand.name)
            .where(*brand_conditions)
            .distinct()
            .order_by(Brand.name, Brand.id)
        )

        city_conditions = [*base, BearingOption.city.is_not(None)]
        if brand_id is not None:
            city_conditions.append(BearingOption.brand_id == brand_id)
        cities = await self.session.execute(
            _listing_select(BearingOption.city)
            .where(*city_conditions)
            .distinct()
            .order_by(BearingOption.city)
        )
        return ListingFilters(
            brands=[(bid, name) for bid, name in brands.all()],
            cities=[c for (c,) in cities.all()],
        )

    async def _split_brand(self, term: str) -> tuple[str, uuid.UUID | None]:
        """'6014-2Z NKE' or 'NKE 6014-2Z', where NKE is an active brand: search '6014-2Z' within
        that brand (the stock list writes items as number + brand). Otherwise the term as is.
        The last word is tried first."""
        words = term.split()
        if len(words) < 2:
            return term, None
        candidates = [(words[-1], " ".join(words[:-1])), (words[0], " ".join(words[1:]))]
        names = {word.lower() for word, _ in candidates}
        rows = await self.session.execute(
            select(Brand.id, func.lower(cast(Brand.name, Text))).where(
                func.lower(cast(Brand.name, Text)).in_(names), Brand.is_active.is_(True)
            )
        )
        found = {name: brand_id for brand_id, name in rows.all()}
        for word, rest in candidates:
            brand_id = found.get(word.lower())
            if brand_id is not None and normalize_bearing_number(rest):
                return rest, brand_id
        return term, None

    async def list_brands_with_options(self) -> list[Brand]:
        """Active brands that have at least one orderable option (the customer's company
        filter), by name."""
        has_option = (
            select(BearingOption.id)
            .join(Bearing, Bearing.id == BearingOption.bearing_id)
            .outerjoin(Supplier, Supplier.id == BearingOption.supplier_id)
            .where(
                BearingOption.brand_id == Brand.id,
                BearingOption.is_active.is_(True),
                Bearing.is_active.is_(True),
                _supplier_ok(),
            )
            .exists()
        )
        stmt = select(Brand).where(Brand.is_active.is_(True), has_option).order_by(Brand.name)
        return list((await self.session.execute(stmt)).scalars())

    async def get_orderable_option(self, option_id: uuid.UUID) -> OrderableOption | None:
        """The option if it and its bearing, brand and supplier are all active (FR-CAT-7)."""
        stmt = (
            select(
                BearingOption.id,
                BearingOption.supplier_id,
                Bearing.number,
                Brand.name,
                Supplier.name,
                BearingOption.type,
                BearingOption.city,
            )
            .join(Bearing, Bearing.id == BearingOption.bearing_id)
            .join(Brand, Brand.id == BearingOption.brand_id)
            .outerjoin(Supplier, Supplier.id == BearingOption.supplier_id)
            .where(BearingOption.id == option_id, *_orderable())
        )
        row = (await self.session.execute(stmt)).one_or_none()
        if row is None:
            return None
        oid, supplier_id, number, brand, supplier, type_, city = row
        return OrderableOption(
            option_id=oid,
            supplier_id=supplier_id,
            bearing_number=number,
            brand_name=brand,
            supplier_name=supplier,
            type=type_,
            city=city,
        )

    async def options_for_bearings(
        self,
        bearing_ids: Sequence[uuid.UUID],
        *,
        active_only: bool,
        brand_id: uuid.UUID | None = None,
        supplier_id: uuid.UUID | None = None,
    ) -> list[OptionRow]:
        """Options of the given bearings with brand and supplier names, no stock."""
        if not bearing_ids:
            return []
        stmt = (
            select(BearingOption, Brand.name, Supplier.name)
            .join(Brand, Brand.id == BearingOption.brand_id)
            .outerjoin(Supplier, Supplier.id == BearingOption.supplier_id)
            .where(BearingOption.bearing_id.in_(bearing_ids))
            .order_by(
                BearingOption.bearing_id,
                Brand.name,
                Supplier.name.nulls_first(),
                BearingOption.type,
                BearingOption.id,
            )
        )
        if active_only:
            stmt = stmt.where(
                BearingOption.is_active.is_(True),
                Brand.is_active.is_(True),
                _supplier_ok(),
            )
        if brand_id is not None:
            stmt = stmt.where(BearingOption.brand_id == brand_id)
        if supplier_id is not None:
            stmt = stmt.where(BearingOption.supplier_id == supplier_id)
        rows = (await self.session.execute(stmt)).all()
        return [OptionRow(option=o, brand_name=b, supplier_name=s) for o, b, s in rows]
