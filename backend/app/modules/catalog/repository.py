"""Catalog reads and search (DATABASE.md §4, FR-CAT-1/2/5/6/7).

Customer-safe: this module never imports or joins option_stock (BR-1; enforced by an
import-linter contract). Admin code reuses the same search with active_only=False.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import ColumnElement, Select, Text, case, cast, func, literal, or_, select, union
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.like import contains_pattern, prefix_pattern
from app.modules.catalog.models import Bearing, BearingOption, Brand
from app.modules.catalog.normalize import normalize_bearing_number
from app.modules.suppliers.models import Supplier

# pg_trgm needs a few characters to say anything useful; shorter terms use prefix match only.
TRIGRAM_MIN_LENGTH = 3


@dataclass(frozen=True)
class OptionRow:
    option: BearingOption
    brand_name: str
    supplier_name: str


@dataclass(frozen=True)
class OrderableOption:
    """An option a customer may check and quote right now, with the names quotes snapshot."""

    option_id: uuid.UUID
    supplier_id: uuid.UUID
    bearing_number: str
    brand_name: str
    supplier_name: str
    type: str | None


def _bearing_ids_with_options(*conditions: ColumnElement[bool]) -> Select[tuple[uuid.UUID]]:
    """Uncorrelated, so Postgres can hash it once instead of re-running it per bearing."""
    return (
        select(BearingOption.bearing_id)
        .join(Brand, Brand.id == BearingOption.brand_id)
        .join(Supplier, Supplier.id == BearingOption.supplier_id)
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
                Supplier.is_active.is_(True),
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

        total = (
            await self.session.execute(select(func.count()).select_from(Bearing).where(*conditions))
        ).scalar_one()
        stmt = select(Bearing).where(*conditions).order_by(*order_by).offset(offset).limit(limit)
        return list((await self.session.execute(stmt)).scalars()), total

    async def get_bearing(self, bearing_id: uuid.UUID) -> Bearing | None:
        return await self.session.get(Bearing, bearing_id)

    async def list_brands_with_options(self) -> list[Brand]:
        """Active brands that have at least one orderable option (the customer's company
        filter), by name."""
        has_option = (
            select(BearingOption.id)
            .join(Bearing, Bearing.id == BearingOption.bearing_id)
            .join(Supplier, Supplier.id == BearingOption.supplier_id)
            .where(
                BearingOption.brand_id == Brand.id,
                BearingOption.is_active.is_(True),
                Bearing.is_active.is_(True),
                Supplier.is_active.is_(True),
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
            )
            .join(Bearing, Bearing.id == BearingOption.bearing_id)
            .join(Brand, Brand.id == BearingOption.brand_id)
            .join(Supplier, Supplier.id == BearingOption.supplier_id)
            .where(
                BearingOption.id == option_id,
                BearingOption.is_active.is_(True),
                Bearing.is_active.is_(True),
                Brand.is_active.is_(True),
                Supplier.is_active.is_(True),
            )
        )
        row = (await self.session.execute(stmt)).one_or_none()
        if row is None:
            return None
        oid, supplier_id, number, brand, supplier, type_ = row
        return OrderableOption(
            option_id=oid,
            supplier_id=supplier_id,
            bearing_number=number,
            brand_name=brand,
            supplier_name=supplier,
            type=type_,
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
            .join(Supplier, Supplier.id == BearingOption.supplier_id)
            .where(BearingOption.bearing_id.in_(bearing_ids))
            .order_by(
                BearingOption.bearing_id,
                Brand.name,
                Supplier.name,
                BearingOption.type,
                BearingOption.id,
            )
        )
        if active_only:
            stmt = stmt.where(
                BearingOption.is_active.is_(True),
                Brand.is_active.is_(True),
                Supplier.is_active.is_(True),
            )
        if brand_id is not None:
            stmt = stmt.where(BearingOption.brand_id == brand_id)
        if supplier_id is not None:
            stmt = stmt.where(BearingOption.supplier_id == supplier_id)
        rows = (await self.session.execute(stmt)).all()
        return [OptionRow(option=o, brand_name=b, supplier_name=s) for o, b, s in rows]
