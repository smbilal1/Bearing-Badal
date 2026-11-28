"""Catalog writes and admin reads, including stock (admin audience only, BR-1).

Bulk methods use Core statements with executemany, so a 50k-row import does not build 50k ORM
objects or hit the asyncpg parameter limit.
"""

import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any
from typing import cast as type_cast

from sqlalchemy import (
    ColumnElement,
    Table,
    Text,
    bindparam,
    cast,
    delete,
    func,
    insert,
    select,
    text,
    update,
)
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.core.exceptions import ConflictError
from app.db.like import contains_pattern
from app.db.paging import fetch_page
from app.modules.catalog.importer import KEEP_CITY, BearingState, ExistingOptionKey, OptionState
from app.modules.catalog.models import Bearing, BearingOption, Brand, CatalogImport
from app.modules.catalog.stock_models import OptionStock
from app.modules.suppliers.models import Supplier

BULK_CHUNK = 1000
# Serialises catalog imports (apply and revert). Transaction-scoped, so it is safe behind
# PgBouncer in transaction mode and released on commit or rollback.
IMPORT_LOCK_KEY = 0x0B3A_C0DE

_bearings = type_cast(Table, Bearing.__table__)
_options = type_cast(Table, BearingOption.__table__)
_brands = type_cast(Table, Brand.__table__)


@dataclass(frozen=True)
class OptionAdminRow:
    option: BearingOption
    bearing_number: str
    brand_name: str
    supplier_name: str | None  # None: the option has no supplier
    qty: int  # 0 when there is no option_stock row
    stock_updated_at: datetime | None
    price: Decimal | None = None


def _chunks[T](items: Sequence[T], size: int = BULK_CHUNK) -> Iterable[Sequence[T]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def _option_conflict() -> ConflictError:
    return ConflictError(
        "An option with this bearing, brand, supplier and type already exists.",
        code="option_exists",
    )


def _bearing_conflict() -> ConflictError:
    return ConflictError("This bearing number already exists.", code="bearing_number_taken")


def _brand_conflict() -> ConflictError:
    return ConflictError("A brand with this name already exists.", code="brand_name_taken")


class CatalogAdminRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _add(self, error: ConflictError, *rows: object) -> None:
        try:
            async with self.session.begin_nested():
                self.session.add_all(rows)
        except IntegrityError as exc:
            raise error from exc

    async def _flush(self, error: ConflictError) -> None:
        """Flush pending changes so unique constraints are checked here, not at commit."""
        try:
            async with self.session.begin_nested():
                await self.session.flush()
        except IntegrityError as exc:
            raise error from exc

    # --- Brands ---------------------------------------------------------------------------

    async def get_brand(self, brand_id: uuid.UUID) -> Brand | None:
        return await self.session.get(Brand, brand_id)

    async def list_brands_all(self) -> list[Brand]:
        return list((await self.session.execute(select(Brand))).scalars())

    async def add_brand(self, brand: Brand) -> None:
        await self._add(_brand_conflict(), brand)

    async def flush_brand(self) -> None:
        await self._flush(_brand_conflict())

    async def search_brands(
        self, *, q: str | None, is_active: bool | None, offset: int, limit: int
    ) -> tuple[list[Brand], int]:
        conditions = []
        if q:
            conditions.append(cast(Brand.name, Text).ilike(contains_pattern(q)))
        if is_active is not None:
            conditions.append(Brand.is_active.is_(is_active))
        rows, total = await fetch_page(
            self.session,
            select(Brand).where(*conditions).order_by(Brand.name, Brand.id),
            select(func.count()).select_from(Brand).where(*conditions),
            offset=offset,
            limit=limit,
        )
        return [row[0] for row in rows], total

    # --- Bearings ---------------------------------------------------------------------------

    async def get_bearing(self, bearing_id: uuid.UUID) -> Bearing | None:
        return await self.session.get(Bearing, bearing_id)

    async def add_bearing(self, bearing: Bearing) -> None:
        await self._add(_bearing_conflict(), bearing)

    async def flush_bearing(self) -> None:
        await self._flush(_bearing_conflict())

    # --- Options and stock ------------------------------------------------------------------

    async def get_option(self, option_id: uuid.UUID) -> BearingOption | None:
        return await self.session.get(BearingOption, option_id)

    async def add_option(self, option: BearingOption, stock: OptionStock) -> None:
        """The option and its stock row are created together (DATABASE.md §3.2)."""
        try:
            async with self.session.begin_nested():
                self.session.add(option)
                await self.session.flush()
                self.session.add(stock)
        except IntegrityError as exc:
            raise _option_conflict() from exc

    async def flush_option(self) -> None:
        await self._flush(_option_conflict())

    async def set_stock(
        self, option_id: uuid.UUID, qty: int, updated_by: uuid.UUID | None, now: datetime
    ) -> None:
        stmt = pg_insert(OptionStock).values(
            option_id=option_id, qty=qty, updated_by=updated_by, updated_at=now
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=[OptionStock.option_id],
            set_={"qty": qty, "updated_by": updated_by, "updated_at": now},
        )
        await self.session.execute(stmt)

    async def set_price(
        self,
        option_id: uuid.UUID,
        price: Decimal | None,
        updated_by: uuid.UUID | None,
        now: datetime,
    ) -> None:
        """Sets (or clears) the price; creates the stock row with qty 0 if it is missing."""
        stmt = pg_insert(OptionStock).values(
            option_id=option_id, qty=0, price=price, updated_by=updated_by, updated_at=now
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=[OptionStock.option_id],
            set_={"price": price, "updated_by": updated_by, "updated_at": now},
        )
        await self.session.execute(stmt)

    async def find_option(
        self,
        bearing_id: uuid.UUID,
        brand_id: uuid.UUID,
        supplier_id: uuid.UUID | None,
        type: str | None,
    ) -> BearingOption | None:
        """The option with this natural key (no supplier and no type count as values)."""
        stmt = select(BearingOption).where(
            BearingOption.bearing_id == bearing_id,
            BearingOption.brand_id == brand_id,
            BearingOption.supplier_id.is_(None)
            if supplier_id is None
            else BearingOption.supplier_id == supplier_id,
            func.coalesce(BearingOption.type, "") == (type or ""),
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_bearing_by_number(self, number_normalized: str) -> Bearing | None:
        stmt = select(Bearing).where(Bearing.number_normalized == number_normalized)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_brand_by_name(self, name: str) -> Brand | None:
        # citext: the comparison ignores case.
        return (
            await self.session.execute(select(Brand).where(Brand.name == name))
        ).scalar_one_or_none()

    async def get_option_rows(self, option_ids: Sequence[uuid.UUID]) -> list[OptionAdminRow]:
        if not option_ids:
            return []
        rows, _ = await self.list_option_rows(option_ids=option_ids, offset=0, limit=None)
        return rows

    async def list_option_rows(
        self,
        *,
        option_ids: Sequence[uuid.UUID] | None = None,
        bearing_id: uuid.UUID | None = None,
        brand_id: uuid.UUID | None = None,
        supplier_id: uuid.UUID | None = None,
        is_active: bool | None = None,
        offset: int,
        limit: int | None,
    ) -> tuple[list[OptionAdminRow], int]:
        conditions: list[ColumnElement[bool]] = []
        if option_ids is not None:
            conditions.append(BearingOption.id.in_(option_ids))
        if bearing_id is not None:
            conditions.append(BearingOption.bearing_id == bearing_id)
        if brand_id is not None:
            conditions.append(BearingOption.brand_id == brand_id)
        if supplier_id is not None:
            conditions.append(BearingOption.supplier_id == supplier_id)
        if is_active is not None:
            conditions.append(BearingOption.is_active.is_(is_active))

        stmt = (
            select(
                BearingOption,
                Bearing.number,
                Brand.name,
                Supplier.name,
                func.coalesce(OptionStock.qty, 0),
                OptionStock.updated_at,
                OptionStock.price,
            )
            .join(Bearing, Bearing.id == BearingOption.bearing_id)
            .join(Brand, Brand.id == BearingOption.brand_id)
            .outerjoin(Supplier, Supplier.id == BearingOption.supplier_id)
            .outerjoin(OptionStock, OptionStock.option_id == BearingOption.id)
            .where(*conditions)
            .order_by(
                Bearing.number_normalized,
                Brand.name,
                Supplier.name.nulls_first(),
                BearingOption.type,
                BearingOption.id,
            )
        )
        page, total = await fetch_page(
            self.session,
            stmt,
            select(func.count()).select_from(BearingOption).where(*conditions),
            offset=offset,
            limit=limit,
        )
        rows = [
            OptionAdminRow(
                option=option,
                bearing_number=number,
                brand_name=brand,
                supplier_name=supplier,
                qty=qty,
                stock_updated_at=stock_updated_at,
                price=price,
            )
            for option, number, brand, supplier, qty, stock_updated_at, price in page
        ]
        return rows, total

    # --- Import support ---------------------------------------------------------------------

    async def lock_imports(self) -> None:
        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(:key)"), {"key": IMPORT_LOCK_KEY}
        )

    async def bearing_states(self, numbers_normalized: Sequence[str]) -> dict[str, BearingState]:
        result: dict[str, BearingState] = {}
        for chunk in _chunks(sorted(set(numbers_normalized))):
            stmt = select(Bearing.id, Bearing.number_normalized, Bearing.description).where(
                Bearing.number_normalized.in_(chunk)
            )
            for bearing_id, number_normalized, description in await self.session.execute(stmt):
                result[number_normalized] = BearingState(id=bearing_id, description=description)
        return result

    async def option_states(
        self, bearing_ids: Sequence[uuid.UUID]
    ) -> dict[ExistingOptionKey, OptionState]:
        result: dict[ExistingOptionKey, OptionState] = {}
        for chunk in _chunks(sorted(set(bearing_ids))):
            stmt = (
                select(
                    BearingOption.id,
                    BearingOption.bearing_id,
                    BearingOption.brand_id,
                    BearingOption.supplier_id,
                    BearingOption.type,
                    BearingOption.supplier_part_no,
                    BearingOption.is_active,
                    BearingOption.city,
                    OptionStock.qty,
                    OptionStock.price,
                )
                .outerjoin(OptionStock, OptionStock.option_id == BearingOption.id)
                .where(BearingOption.bearing_id.in_(chunk))
            )
            for row in await self.session.execute(stmt):
                key = (row.bearing_id, row.brand_id, row.supplier_id, row.type or "")
                result[key] = OptionState(
                    id=row.id,
                    supplier_part_no=row.supplier_part_no,
                    is_active=row.is_active,
                    qty=row.qty,
                    city=row.city,
                    price=row.price,
                )
        return result

    async def insert_brands(self, rows: Sequence[tuple[uuid.UUID, str]], now: datetime) -> None:
        """(id, name) pairs: brands an import creates."""
        for chunk in _chunks(rows):
            await self.session.execute(
                insert(_brands),
                [
                    {
                        "id": bid,
                        "name": name,
                        "is_active": True,
                        "created_at": now,
                        "updated_at": now,
                    }
                    for bid, name in chunk
                ],
            )

    async def delete_unused_brands(self, brand_ids: Sequence[uuid.UUID]) -> None:
        """Deletes the brands that no option references any more (revert of an import that
        created them); a brand still in use is kept."""
        for chunk in _chunks(brand_ids):
            in_use = select(BearingOption.id).where(BearingOption.brand_id == _brands.c.id)
            await self.session.execute(
                delete(_brands).where(_brands.c.id.in_(chunk), ~in_use.exists())
            )

    async def upsert_prices(
        self,
        rows: Sequence[tuple[uuid.UUID, Decimal | None]],
        updated_by: uuid.UUID | None,
        now: datetime,
    ) -> None:
        """(option_id, price) pairs; creates missing option_stock rows with qty 0."""
        for chunk in _chunks(rows):
            stmt = pg_insert(OptionStock).values(
                [
                    {
                        "option_id": oid,
                        "qty": 0,
                        "price": price,
                        "updated_by": updated_by,
                        "updated_at": now,
                    }
                    for oid, price in chunk
                ]
            )
            stmt = stmt.on_conflict_do_update(
                index_elements=[OptionStock.option_id],
                set_={
                    "price": stmt.excluded.price,
                    "updated_by": stmt.excluded.updated_by,
                    "updated_at": stmt.excluded.updated_at,
                },
            )
            await self.session.execute(stmt)

    async def insert_bearings(self, rows: Sequence[dict[str, Any]], now: datetime) -> None:
        for chunk in _chunks(rows):
            await self.session.execute(
                insert(_bearings),
                [{**r, "is_active": True, "created_at": now, "updated_at": now} for r in chunk],
            )

    async def insert_options(self, rows: Sequence[dict[str, Any]], now: datetime) -> None:
        for chunk in _chunks(rows):
            await self.session.execute(
                insert(_options),
                [{**r, "created_at": now, "updated_at": now} for r in chunk],
            )

    async def upsert_stock(
        self, rows: Sequence[tuple[uuid.UUID, int]], updated_by: uuid.UUID | None, now: datetime
    ) -> None:
        """(option_id, qty) pairs; creates missing option_stock rows."""
        for chunk in _chunks(rows):
            stmt = pg_insert(OptionStock).values(
                [
                    {"option_id": oid, "qty": qty, "updated_by": updated_by, "updated_at": now}
                    for oid, qty in chunk
                ]
            )
            stmt = stmt.on_conflict_do_update(
                index_elements=[OptionStock.option_id],
                set_={
                    "qty": stmt.excluded.qty,
                    "updated_by": stmt.excluded.updated_by,
                    "updated_at": stmt.excluded.updated_at,
                },
            )
            await self.session.execute(stmt)

    async def update_bearing_descriptions(
        self, rows: Sequence[tuple[uuid.UUID, str | None]], now: datetime
    ) -> None:
        table = _bearings
        stmt = (
            update(table)
            .where(table.c.id == bindparam("b_id"))
            .values(description=bindparam("b_description"), updated_at=now)
        )
        for chunk in _chunks(rows):
            await self.session.execute(
                stmt, [{"b_id": bid, "b_description": desc} for bid, desc in chunk]
            )

    async def update_options(
        self, rows: Sequence[tuple[uuid.UUID, str | None, bool, str | None]], now: datetime
    ) -> None:
        """(option_id, supplier_part_no, is_active, city) tuples. city KEEP_CITY leaves the
        option's city unchanged."""
        table = _options
        for keep in (False, True):
            values: dict[str, Any] = {
                "supplier_part_no": bindparam("o_part_no"),
                "is_active": bindparam("o_active"),
                "updated_at": now,
            }
            if not keep:
                values["city"] = bindparam("o_city")
            stmt = update(table).where(table.c.id == bindparam("o_id")).values(**values)
            selected = [r for r in rows if (r[3] == KEEP_CITY) is keep]
            for chunk in _chunks(selected):
                params: list[dict[str, Any]] = []
                for oid, part, active, city in chunk:
                    param = {"o_id": oid, "o_part_no": part, "o_active": active}
                    if not keep:
                        param["o_city"] = city
                    params.append(param)
                await self.session.execute(stmt, params)

    async def delete_created_rows(
        self, option_ids: Sequence[uuid.UUID], bearing_ids: Sequence[uuid.UUID]
    ) -> bool:
        """Deletes options (with their stock) and bearings an import created. Returns False and
        changes nothing if anything else references them by now (e.g. a quote, or an option
        added by hand to a created bearing)."""
        try:
            async with self.session.begin_nested():
                for chunk in _chunks(option_ids):
                    await self.session.execute(
                        delete(OptionStock).where(OptionStock.option_id.in_(chunk))
                    )
                    await self.session.execute(delete(_options).where(_options.c.id.in_(chunk)))
                for chunk in _chunks(bearing_ids):
                    await self.session.execute(delete(_bearings).where(_bearings.c.id.in_(chunk)))
        except IntegrityError:
            return False
        return True

    async def deactivate_bearings(self, bearing_ids: Sequence[uuid.UUID], now: datetime) -> None:
        for chunk in _chunks(bearing_ids):
            await self.session.execute(
                update(_bearings)
                .where(_bearings.c.id.in_(chunk))
                .values(is_active=False, updated_at=now)
            )

    async def deactivate_options(self, option_ids: Sequence[uuid.UUID], now: datetime) -> None:
        for chunk in _chunks(option_ids):
            await self.session.execute(
                update(_options)
                .where(_options.c.id.in_(chunk))
                .values(is_active=False, updated_at=now)
            )

    # --- Import records ---------------------------------------------------------------------

    async def add_import(self, record: CatalogImport) -> None:
        self.session.add(record)
        await self.session.flush()

    async def get_import(
        self, import_id: uuid.UUID, *, for_update: bool = False
    ) -> CatalogImport | None:
        stmt = select(CatalogImport).where(CatalogImport.id == import_id)
        if for_update:
            stmt = stmt.with_for_update().execution_options(populate_existing=True)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def latest_applied_import_id(self) -> uuid.UUID | None:
        stmt = (
            select(CatalogImport.id)
            .where(CatalogImport.status == "applied")
            .order_by(CatalogImport.applied_at.desc(), CatalogImport.id.desc())
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_imports(self, *, offset: int, limit: int) -> tuple[list[CatalogImport], int]:
        rows, total = await fetch_page(
            self.session,
            select(CatalogImport)
            .options(
                defer(CatalogImport.rows, raiseload=True),
                defer(CatalogImport.snapshot, raiseload=True),
                defer(CatalogImport.error_report, raiseload=True),
            )
            .order_by(CatalogImport.created_at.desc(), CatalogImport.id.desc()),
            select(func.count()).select_from(CatalogImport),
            offset=offset,
            limit=limit,
        )
        return [row[0] for row in rows], total
