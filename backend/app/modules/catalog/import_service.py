"""Catalog import workflow (FR-ADM-2, NFR-7): upload -> preview -> apply -> revert.

- Preview parses and validates the file and stores its rows, with no catalog changes.
- Apply re-validates the stored rows against the catalog as it is now, then writes everything in
  one transaction and keeps a snapshot of the values it replaced.
- Brands named in the file that do not exist yet are created by apply (and removed by revert).
- Revert restores that snapshot and deletes the rows the import created, so re-importing the
  same file afterwards behaves like the first time. If something references those rows by
  then (from B4: a quote), they are deactivated instead. Only the most recent applied import
  can be reverted, so a revert never undoes a later import. Manual edits made since the import
  to the same rows are overwritten by the revert.

Apply and revert take a transaction-scoped advisory lock, so imports never interleave.
"""

import asyncio
import uuid
from collections.abc import Callable, Sequence
from decimal import Decimal

from uuid_utils.compat import uuid7

from app.core.clock import Clock, utcnow
from app.core.exceptions import ConflictError, NotFoundError
from app.core.uow import UnitOfWork
from app.modules.catalog.admin_repository import CatalogAdminRepository
from app.modules.catalog.importer import (
    KEEP_CITY,
    MAX_REPORTED_ERRORS,
    ImportPlan,
    NamedRef,
    RawRow,
    RowError,
    ValidRow,
    name_index,
    new_brand_refs,
    parse_catalog_file,
    plan_import,
    validate_rows,
)
from app.modules.catalog.models import CatalogImport
from app.modules.suppliers.repository import SupplierRepository

MAX_PAGE_SIZE = 100
MAX_FILENAME_LENGTH = 255


class CatalogImportService:
    def __init__(
        self,
        *,
        uow: UnitOfWork,
        admin: CatalogAdminRepository,
        suppliers: SupplierRepository,
        clock: Clock = utcnow,
        new_id: Callable[[], uuid.UUID] = uuid7,
    ) -> None:
        self.uow = uow
        self.admin = admin
        self.suppliers = suppliers
        self.clock = clock
        self.new_id = new_id

    async def preview(self, *, data: bytes, filename: str, admin_id: uuid.UUID) -> CatalogImport:
        raw_rows = await asyncio.to_thread(parse_catalog_file, data, filename)
        valid, errors, plan = await self._plan(raw_rows)
        record = CatalogImport(
            id=uuid7(),
            admin_id=admin_id,
            filename=filename[:MAX_FILENAME_LENGTH],
            status="previewed",
            rows=[row.to_json() for row in raw_rows],
            snapshot=None,
            created_at=self.clock(),
        )
        _record_validation(record, raw_rows, valid, errors, plan)
        await self.admin.add_import(record)
        await self.uow.commit()
        return record

    async def apply(self, import_id: uuid.UUID) -> CatalogImport:
        """Returns the import with status 'applied', or 'failed' if the catalog changed since
        the preview so that some rows are no longer valid (nothing is written then)."""
        await self.admin.lock_imports()
        record = await self._get_for_update(import_id)
        if record.status != "previewed":
            raise ConflictError(
                f"This import is {record.status}; only a previewed import can be applied.",
                code="import_not_previewed",
            )
        if record.rows_error:
            raise ConflictError(
                "This import has errors. Fix the file and upload it again.",
                code="import_has_errors",
            )
        raw_rows = [RawRow.from_json(row) for row in record.rows]
        valid, errors, plan = await self._plan(raw_rows)
        _record_validation(record, raw_rows, valid, errors, plan)
        record.rows = []  # no longer needed; keeps the table small
        if errors:
            record.status = "failed"
            await self.uow.commit()
            return record

        now = self.clock()
        await self.admin.insert_brands([(b.id, b.name) for b in plan.new_brands], now)
        await self.admin.insert_bearings(plan.new_bearings, now)
        await self.admin.update_bearing_descriptions(
            [(c.id, c.description) for c in plan.bearing_changes], now
        )
        await self.admin.insert_options(plan.new_options, now)
        await self.admin.update_options(
            [(c.id, c.supplier_part_no, c.is_active, c.city) for c in plan.option_changes], now
        )
        # updated_by stays null for imports (DATABASE.md §3.2).
        await self.admin.upsert_stock([(c.option_id, c.qty) for c in plan.stock_changes], None, now)
        await self.admin.upsert_prices(
            [(c.option_id, c.price) for c in plan.price_changes], None, now
        )
        record.status = "applied"
        record.applied_at = now
        record.snapshot = plan.snapshot()
        await self.uow.commit()
        return record

    async def revert(self, import_id: uuid.UUID) -> CatalogImport:
        await self.admin.lock_imports()
        record = await self._get_for_update(import_id)
        if record.status != "applied":
            raise ConflictError(
                f"This import is {record.status}; only an applied import can be reverted.",
                code="import_not_applied",
            )
        if await self.admin.latest_applied_import_id() != record.id:
            raise ConflictError(
                "A later import has been applied. Revert that one first.",
                code="import_not_latest",
            )
        snapshot = record.snapshot or {}
        now = self.clock()
        created_options = _ids(snapshot.get("created_option_ids", []))
        created_bearings = _ids(snapshot.get("created_bearing_ids", []))
        if not await self.admin.delete_created_rows(created_options, created_bearings):
            await self.admin.deactivate_options(created_options, now)
            await self.admin.deactivate_bearings(created_bearings, now)
        # Brands the import created go too, unless something uses them by now.
        await self.admin.delete_unused_brands(_ids(snapshot.get("created_brand_ids", [])))
        await self.admin.update_bearing_descriptions(
            [(uuid.UUID(b["id"]), b["description"]) for b in snapshot.get("bearings", [])], now
        )
        options = snapshot.get("options", [])
        await self.admin.update_options(
            [
                (uuid.UUID(o["id"]), o["supplier_part_no"], bool(o["is_active"]), o["city"])
                for o in options
                if "city" in o
            ],
            now,
        )
        # Imports applied before cities existed (2026-10-27) did not change the city: keep it.
        await self.admin.update_options(
            [
                (uuid.UUID(o["id"]), o["supplier_part_no"], bool(o["is_active"]), KEEP_CITY)
                for o in options
                if "city" not in o
            ],
            now,
        )
        await self.admin.upsert_stock(
            [(uuid.UUID(s["option_id"]), s["qty"] or 0) for s in snapshot.get("stock", [])],
            None,
            now,
        )
        # Imports applied before prices existed (2026-11-25) have no "prices": nothing to undo.
        await self.admin.upsert_prices(
            [
                (uuid.UUID(c["option_id"]), None if c["price"] is None else Decimal(c["price"]))
                for c in snapshot.get("prices", [])
            ],
            None,
            now,
        )
        record.status = "reverted"
        record.reverted_at = now
        await self.uow.commit()
        return record

    async def get(self, import_id: uuid.UUID) -> CatalogImport:
        record = await self.admin.get_import(import_id)
        if record is None:
            raise NotFoundError("Import not found.")
        return record

    async def list_imports(
        self, *, offset: int = 0, limit: int = 50
    ) -> tuple[list[CatalogImport], int]:
        return await self.admin.list_imports(
            offset=max(offset, 0), limit=min(max(limit, 1), MAX_PAGE_SIZE)
        )

    async def _get_for_update(self, import_id: uuid.UUID) -> CatalogImport:
        record = await self.admin.get_import(import_id, for_update=True)
        if record is None:
            raise NotFoundError("Import not found.")
        return record

    async def _plan(
        self, raw_rows: Sequence[RawRow]
    ) -> tuple[list[ValidRow], list[RowError], ImportPlan]:
        brands = name_index(
            [NamedRef(b.id, b.name, b.is_active) for b in await self.admin.list_brands_all()]
        )
        new_brands = new_brand_refs(raw_rows, brands, self.new_id)
        brands = {**brands, **name_index(new_brands)}
        suppliers = name_index(
            [NamedRef(s.id, s.name, s.is_active) for s in await self.suppliers.list_all()]
        )
        valid, errors = await asyncio.to_thread(validate_rows, raw_rows, brands, suppliers)
        bearings = await self.admin.bearing_states([r.number_normalized for r in valid])
        options = await self.admin.option_states([b.id for b in bearings.values()])
        plan = plan_import(valid, bearings, options, self.new_id)
        used_brands = {row.brand_id for row in valid}
        plan.new_brands = [b for b in new_brands if b.id in used_brands]
        return valid, errors, plan


def _record_validation(
    record: CatalogImport,
    raw_rows: Sequence[RawRow],
    valid: Sequence[ValidRow],
    errors: Sequence[RowError],
    plan: ImportPlan,
) -> None:
    record.rows_total = len(raw_rows)
    record.rows_ok = len(valid)
    record.rows_error = len({e.line for e in errors})
    record.error_report = [e.to_json() for e in errors[:MAX_REPORTED_ERRORS]]
    record.summary = plan.summary()


def _ids(values: Sequence[str]) -> list[uuid.UUID]:
    return [uuid.UUID(v) for v in values]
