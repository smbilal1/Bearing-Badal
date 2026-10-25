"""In-memory fakes of the catalog and supplier repositories (see tests/fakes.py).

One CatalogStore is shared by every fake, like one database. The fakes mirror the database
rules the services rely on: case-insensitive unique names, unique number_normalized, the
option natural key, and 'missing stock row = 0'. Search ranking and SQL-only behaviour are
covered by tests/integration/test_catalog_db.py.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.core.exceptions import ConflictError
from app.modules.catalog.admin_repository import CatalogAdminRepository, OptionAdminRow
from app.modules.catalog.importer import BearingState, ExistingOptionKey, OptionState
from app.modules.catalog.models import Bearing, BearingOption, Brand, CatalogImport
from app.modules.catalog.normalize import normalize_bearing_number
from app.modules.catalog.repository import CatalogRepository, OptionRow, OrderableOption
from app.modules.catalog.stock_models import OptionStock
from app.modules.suppliers.models import Supplier, SupplierEmail
from app.modules.suppliers.repository import SupplierEmailRepository, SupplierRepository


@dataclass
class CatalogStore:
    brands: dict[uuid.UUID, Brand] = field(default_factory=dict)
    suppliers: dict[uuid.UUID, Supplier] = field(default_factory=dict)
    supplier_emails: dict[uuid.UUID, SupplierEmail] = field(default_factory=dict)
    bearings: dict[uuid.UUID, Bearing] = field(default_factory=dict)
    options: dict[uuid.UUID, BearingOption] = field(default_factory=dict)
    stock: dict[uuid.UUID, OptionStock] = field(default_factory=dict)
    imports: dict[uuid.UUID, CatalogImport] = field(default_factory=dict)
    import_locks: int = 0
    referenced: bool = False  # simulate rows referenced elsewhere (e.g. by a quote, from B4)

    def option_key(self, o: BearingOption) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID, str]:
        return (o.bearing_id, o.brand_id, o.supplier_id, o.type or "")


def _duplicate_names(rows: Sequence[Brand] | Sequence[Supplier]) -> bool:
    names = [r.name.lower() for r in rows]
    return len(names) != len(set(names))


def _page[T](items: list[T], offset: int, limit: int | None) -> list[T]:
    return items[offset:] if limit is None else items[offset : offset + limit]


# --- Suppliers ---------------------------------------------------------------------------


class FakeSupplierRepository(SupplierRepository):
    def __init__(self, store: CatalogStore) -> None:
        self.store = store

    async def get(self, supplier_id: uuid.UUID) -> Supplier | None:
        return self.store.suppliers.get(supplier_id)

    async def list_all(self) -> list[Supplier]:
        return list(self.store.suppliers.values())

    async def add(self, supplier: Supplier) -> None:
        if _duplicate_names([*self.store.suppliers.values(), supplier]):
            raise ConflictError("Supplier name taken.", code="supplier_name_taken")
        self.store.suppliers[supplier.id] = supplier

    async def flush_rename(self) -> None:
        if _duplicate_names(list(self.store.suppliers.values())):
            raise ConflictError("Supplier name taken.", code="supplier_name_taken")

    async def search(
        self, *, q: str | None, is_active: bool | None, offset: int, limit: int
    ) -> tuple[list[Supplier], int]:
        items = sorted(
            (
                s
                for s in self.store.suppliers.values()
                if (is_active is None or s.is_active == is_active)
                and (not q or q.lower() in s.name.lower())
            ),
            key=lambda s: s.name.lower(),
        )
        return _page(items, offset, limit), len(items)


class FakeSupplierEmailRepository(SupplierEmailRepository):
    def __init__(self, store: CatalogStore) -> None:
        self.store = store

    async def list_for_supplier(self, supplier_id: uuid.UUID) -> list[SupplierEmail]:
        return [e for e in self.store.supplier_emails.values() if e.supplier_id == supplier_id]

    async def list_for_suppliers(
        self, supplier_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, list[SupplierEmail]]:
        return {sid: await self.list_for_supplier(sid) for sid in supplier_ids}

    async def get(self, supplier_id: uuid.UUID, email_id: uuid.UUID) -> SupplierEmail | None:
        email = self.store.supplier_emails.get(email_id)
        return email if email and email.supplier_id == supplier_id else None

    async def add(self, email: SupplierEmail) -> None:
        if any(
            e.supplier_id == email.supplier_id and e.email.lower() == email.email.lower()
            for e in self.store.supplier_emails.values()
        ):
            raise ConflictError("Email exists.", code="supplier_email_exists")
        self.store.supplier_emails[email.id] = email


# --- Catalog -----------------------------------------------------------------------------


class FakeCatalogRepository(CatalogRepository):
    """Approximates trigram similarity with a substring match."""

    def __init__(self, store: CatalogStore) -> None:
        self.store = store

    def _option_ok(
        self,
        o: BearingOption,
        active_only: bool,
        brand_id: uuid.UUID | None,
        supplier_id: uuid.UUID | None,
    ) -> bool:
        brand, supplier = self.store.brands[o.brand_id], self.store.suppliers[o.supplier_id]
        return (
            (not active_only or (o.is_active and brand.is_active and supplier.is_active))
            and (brand_id is None or o.brand_id == brand_id)
            and (supplier_id is None or o.supplier_id == supplier_id)
        )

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
        term = (q or "").strip()
        norm = normalize_bearing_number(term)
        filtered = active_only or brand_id is not None or supplier_id is not None
        results: list[tuple[int, Bearing]] = []
        for b in self.store.bearings.values():
            if (active_only and not b.is_active) or (
                is_active is not None and b.is_active != is_active
            ):
                continue
            options = [
                o
                for o in self.store.options.values()
                if o.bearing_id == b.id and self._option_ok(o, active_only, brand_id, supplier_id)
            ]
            if filtered and not options:
                continue
            if not term:
                results.append((0, b))
                continue
            names = " ".join(
                f"{self.store.brands[o.brand_id].name} {self.store.suppliers[o.supplier_id].name}"
                for o in options
            ).lower()
            if norm and b.number_normalized == norm:
                results.append((0, b))
            elif norm and b.number_normalized.startswith(norm):
                results.append((1, b))
            elif (norm and len(norm) >= 3 and norm in b.number_normalized) or term.lower() in names:
                results.append((2, b))
        results.sort(key=lambda r: (r[0], r[1].number_normalized))
        items = [b for _, b in results]
        return _page(items, offset, limit), len(items)

    async def get_bearing(self, bearing_id: uuid.UUID) -> Bearing | None:
        return self.store.bearings.get(bearing_id)

    async def get_orderable_option(self, option_id: uuid.UUID) -> OrderableOption | None:
        o = self.store.options.get(option_id)
        if o is None or not self._option_ok(o, True, None, None):
            return None
        bearing = self.store.bearings[o.bearing_id]
        if not bearing.is_active:
            return None
        return OrderableOption(
            option_id=o.id,
            supplier_id=o.supplier_id,
            bearing_number=bearing.number,
            brand_name=self.store.brands[o.brand_id].name,
            supplier_name=self.store.suppliers[o.supplier_id].name,
            type=o.type,
        )

    async def list_brands_with_options(self) -> list[Brand]:
        ids = {
            o.brand_id
            for o in self.store.options.values()
            if self._option_ok(o, True, None, None) and self.store.bearings[o.bearing_id].is_active
        }
        return sorted(
            (b for b in self.store.brands.values() if b.id in ids and b.is_active),
            key=lambda b: b.name.lower(),
        )

    async def options_for_bearings(
        self,
        bearing_ids: Sequence[uuid.UUID],
        *,
        active_only: bool,
        brand_id: uuid.UUID | None = None,
        supplier_id: uuid.UUID | None = None,
    ) -> list[OptionRow]:
        return [
            OptionRow(
                option=o,
                brand_name=self.store.brands[o.brand_id].name,
                supplier_name=self.store.suppliers[o.supplier_id].name,
            )
            for o in self.store.options.values()
            if o.bearing_id in bearing_ids
            and self._option_ok(o, active_only, brand_id, supplier_id)
        ]


class FakeCatalogAdminRepository(CatalogAdminRepository):
    def __init__(self, store: CatalogStore) -> None:
        self.store = store

    # Brands
    async def get_brand(self, brand_id: uuid.UUID) -> Brand | None:
        return self.store.brands.get(brand_id)

    async def list_brands_all(self) -> list[Brand]:
        return list(self.store.brands.values())

    async def add_brand(self, brand: Brand) -> None:
        if _duplicate_names([*self.store.brands.values(), brand]):
            raise ConflictError("Brand name taken.", code="brand_name_taken")
        self.store.brands[brand.id] = brand

    async def flush_brand(self) -> None:
        if _duplicate_names(list(self.store.brands.values())):
            raise ConflictError("Brand name taken.", code="brand_name_taken")

    async def search_brands(
        self, *, q: str | None, is_active: bool | None, offset: int, limit: int
    ) -> tuple[list[Brand], int]:
        items = sorted(
            (
                b
                for b in self.store.brands.values()
                if (is_active is None or b.is_active == is_active)
                and (not q or q.lower() in b.name.lower())
            ),
            key=lambda b: b.name.lower(),
        )
        return _page(items, offset, limit), len(items)

    # Bearings
    async def get_bearing(self, bearing_id: uuid.UUID) -> Bearing | None:
        return self.store.bearings.get(bearing_id)

    def _check_bearings(self, bearings: list[Bearing]) -> None:
        numbers = [b.number_normalized for b in bearings]
        if len(numbers) != len(set(numbers)):
            raise ConflictError("Bearing number taken.", code="bearing_number_taken")

    async def add_bearing(self, bearing: Bearing) -> None:
        self._check_bearings([*self.store.bearings.values(), bearing])
        self.store.bearings[bearing.id] = bearing

    async def flush_bearing(self) -> None:
        self._check_bearings(list(self.store.bearings.values()))

    # Options and stock
    async def get_option(self, option_id: uuid.UUID) -> BearingOption | None:
        return self.store.options.get(option_id)

    def _check_options(self, options: list[BearingOption]) -> None:
        keys = [self.store.option_key(o) for o in options]
        if len(keys) != len(set(keys)):
            raise ConflictError("Option exists.", code="option_exists")

    async def add_option(self, option: BearingOption, stock: OptionStock) -> None:
        self._check_options([*self.store.options.values(), option])
        self.store.options[option.id] = option
        self.store.stock[option.id] = stock

    async def flush_option(self) -> None:
        self._check_options(list(self.store.options.values()))

    async def set_stock(
        self, option_id: uuid.UUID, qty: int, updated_by: uuid.UUID | None, now: datetime
    ) -> None:
        self.store.stock[option_id] = OptionStock(
            option_id=option_id, qty=qty, updated_by=updated_by, updated_at=now
        )

    def _row(self, o: BearingOption) -> OptionAdminRow:
        stock = self.store.stock.get(o.id)
        return OptionAdminRow(
            option=o,
            bearing_number=self.store.bearings[o.bearing_id].number,
            brand_name=self.store.brands[o.brand_id].name,
            supplier_name=self.store.suppliers[o.supplier_id].name,
            qty=stock.qty if stock else 0,
            stock_updated_at=stock.updated_at if stock else None,
        )

    async def get_option_rows(self, option_ids: Sequence[uuid.UUID]) -> list[OptionAdminRow]:
        return [self._row(self.store.options[i]) for i in option_ids if i in self.store.options]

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
        items = [
            self._row(o)
            for o in self.store.options.values()
            if (option_ids is None or o.id in option_ids)
            and (bearing_id is None or o.bearing_id == bearing_id)
            and (brand_id is None or o.brand_id == brand_id)
            and (supplier_id is None or o.supplier_id == supplier_id)
            and (is_active is None or o.is_active == is_active)
        ]
        return _page(items, offset, limit), len(items)

    # Import support
    async def lock_imports(self) -> None:
        self.store.import_locks += 1

    async def bearing_states(self, numbers_normalized: Sequence[str]) -> dict[str, BearingState]:
        wanted = set(numbers_normalized)
        return {
            b.number_normalized: BearingState(id=b.id, description=b.description)
            for b in self.store.bearings.values()
            if b.number_normalized in wanted
        }

    async def option_states(
        self, bearing_ids: Sequence[uuid.UUID]
    ) -> dict[ExistingOptionKey, OptionState]:
        wanted = set(bearing_ids)
        result: dict[ExistingOptionKey, OptionState] = {}
        for o in self.store.options.values():
            if o.bearing_id in wanted:
                stock = self.store.stock.get(o.id)
                result[self.store.option_key(o)] = OptionState(
                    id=o.id,
                    supplier_part_no=o.supplier_part_no,
                    is_active=o.is_active,
                    qty=stock.qty if stock else None,
                )
        return result

    async def insert_bearings(self, rows: Sequence[dict[str, Any]], now: datetime) -> None:
        for r in rows:
            await self.add_bearing(Bearing(**r, is_active=True, created_at=now, updated_at=now))

    async def insert_options(self, rows: Sequence[dict[str, Any]], now: datetime) -> None:
        for r in rows:
            option = BearingOption(**r, created_at=now, updated_at=now)
            self._check_options([*self.store.options.values(), option])
            self.store.options[option.id] = option

    async def upsert_stock(
        self, rows: Sequence[tuple[uuid.UUID, int]], updated_by: uuid.UUID | None, now: datetime
    ) -> None:
        for option_id, qty in rows:
            await self.set_stock(option_id, qty, updated_by, now)

    async def update_bearing_descriptions(
        self, rows: Sequence[tuple[uuid.UUID, str | None]], now: datetime
    ) -> None:
        for bearing_id, description in rows:
            self.store.bearings[bearing_id].description = description
            self.store.bearings[bearing_id].updated_at = now

    async def update_options(
        self, rows: Sequence[tuple[uuid.UUID, str | None, bool]], now: datetime
    ) -> None:
        for option_id, part_no, is_active in rows:
            option = self.store.options[option_id]
            option.supplier_part_no, option.is_active, option.updated_at = part_no, is_active, now

    async def delete_created_rows(
        self, option_ids: Sequence[uuid.UUID], bearing_ids: Sequence[uuid.UUID]
    ) -> bool:
        """Mirrors the RESTRICT foreign keys: a bearing that still has other options stays."""
        remaining = [o for o in self.store.options.values() if o.id not in set(option_ids)]
        if any(o.bearing_id in set(bearing_ids) for o in remaining) or self.store.referenced:
            return False
        for option_id in option_ids:
            self.store.options.pop(option_id, None)
            self.store.stock.pop(option_id, None)
        for bearing_id in bearing_ids:
            self.store.bearings.pop(bearing_id, None)
        return True

    async def deactivate_bearings(self, bearing_ids: Sequence[uuid.UUID], now: datetime) -> None:
        for bearing_id in bearing_ids:
            self.store.bearings[bearing_id].is_active = False

    async def deactivate_options(self, option_ids: Sequence[uuid.UUID], now: datetime) -> None:
        for option_id in option_ids:
            self.store.options[option_id].is_active = False

    # Import records
    async def add_import(self, record: CatalogImport) -> None:
        self.store.imports[record.id] = record

    async def get_import(
        self, import_id: uuid.UUID, *, for_update: bool = False
    ) -> CatalogImport | None:
        return self.store.imports.get(import_id)

    async def latest_applied_import_id(self) -> uuid.UUID | None:
        applied = [i for i in self.store.imports.values() if i.status == "applied"]
        if not applied:
            return None
        return max(applied, key=lambda i: (i.applied_at or datetime.min, i.id)).id

    async def list_imports(self, *, offset: int, limit: int) -> tuple[list[CatalogImport], int]:
        items = sorted(self.store.imports.values(), key=lambda i: i.created_at, reverse=True)
        return _page(items, offset, limit), len(items)
