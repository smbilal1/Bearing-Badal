"""Catalog maintenance for admins: brands, bearings, options and stock (FR-ADM-1, FR-ADM-3).

The only service that edits stock by hand. Nothing here is deleted: options and quotes keep
their references, so 'remove' means is_active = false (DATABASE.md §1, principle 3).
"""

import uuid
from collections.abc import Mapping
from decimal import Decimal

from uuid_utils.compat import uuid7

from app.core.clock import Clock, utcnow
from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.core.uow import UnitOfWork
from app.modules.catalog.admin_repository import CatalogAdminRepository, OptionAdminRow
from app.modules.catalog.importer import (
    MAX_LENGTHS,
    MAX_PRICE,
    MAX_STOCK_QTY,
    clean_brand_name,
    strip_brand_suffix,
)
from app.modules.catalog.models import Bearing, BearingOption, Brand
from app.modules.catalog.normalize import normalize_bearing_number, normalize_city
from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.stock_models import OptionStock
from app.modules.suppliers.admin_service import clean_name
from app.modules.suppliers.models import Supplier
from app.modules.suppliers.repository import SupplierRepository

MAX_PAGE_SIZE = 100
BRAND_FIELDS = frozenset({"name", "is_active"})
BEARING_FIELDS = frozenset({"number", "description", "is_active"})
OPTION_FIELDS = frozenset(
    {"brand_id", "supplier_id", "type", "supplier_part_no", "city", "is_active"}
)


def _page(offset: int, limit: int) -> tuple[int, int]:
    return max(offset, 0), min(max(limit, 1), MAX_PAGE_SIZE)


def _check_fields(changes: Mapping[str, object], allowed: frozenset[str]) -> None:
    unknown = set(changes) - allowed
    if unknown:
        raise InvalidInputError(f"Cannot update: {', '.join(sorted(unknown))}.")
    if "is_active" in changes and changes["is_active"] is None:
        raise InvalidInputError("is_active cannot be null.")


def _optional_text(value: object, column: str) -> str | None:
    text = " ".join(str(value).split()) if value is not None else ""
    if len(text) > MAX_LENGTHS[column]:
        raise InvalidInputError(
            f"{column} is longer than {MAX_LENGTHS[column]} characters.", code="invalid_input"
        )
    return text or None


def clean_city(value: object) -> str | None:
    """Trimmed, one capitalisation ('lahore' -> 'Lahore'); blank clears it."""
    return normalize_city(_optional_text(value, "city"))


def clean_bearing_number(value: object) -> tuple[str, str]:
    """Returns (number as displayed, number_normalized)."""
    number = " ".join(str(value or "").split())
    normalized = normalize_bearing_number(number)
    if not normalized:
        raise InvalidInputError(
            "Bearing number must contain letters or digits.", code="invalid_bearing_number"
        )
    if len(number) > MAX_LENGTHS["bearing_number"]:
        raise InvalidInputError(
            f"Bearing number is longer than {MAX_LENGTHS['bearing_number']} characters.",
            code="invalid_bearing_number",
        )
    return number, normalized


def check_qty(qty: int) -> int:
    if not 0 <= qty <= MAX_STOCK_QTY:
        raise InvalidInputError(
            f"Stock must be between 0 and {MAX_STOCK_QTY}.", code="invalid_stock"
        )
    return qty


def check_price(price: Decimal | None) -> Decimal | None:
    if price is not None and not 0 <= price <= MAX_PRICE:
        raise InvalidInputError(f"Price must be between 0 and {MAX_PRICE}.", code="invalid_price")
    return price


class CatalogAdminService:
    def __init__(
        self,
        *,
        uow: UnitOfWork,
        catalog: CatalogRepository,
        admin: CatalogAdminRepository,
        suppliers: SupplierRepository,
        clock: Clock = utcnow,
    ) -> None:
        self.uow = uow
        self.catalog = catalog
        self.admin = admin
        self.suppliers = suppliers
        self.clock = clock

    # --- Brands -----------------------------------------------------------------------------

    async def create_brand(self, name: str) -> Brand:
        now = self.clock()
        brand = Brand(
            id=uuid7(),
            name=clean_name(name, "Brand"),
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        await self.admin.add_brand(brand)
        await self.uow.commit()
        return brand

    async def search_brands(
        self,
        *,
        q: str | None = None,
        is_active: bool | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[Brand], int]:
        offset, limit = _page(offset, limit)
        return await self.admin.search_brands(
            q=q.strip() if q else None, is_active=is_active, offset=offset, limit=limit
        )

    async def get_brand(self, brand_id: uuid.UUID) -> Brand:
        brand = await self.admin.get_brand(brand_id)
        if brand is None:
            raise NotFoundError("Brand not found.")
        return brand

    async def update_brand(self, brand_id: uuid.UUID, changes: Mapping[str, object]) -> Brand:
        _check_fields(changes, BRAND_FIELDS)
        brand = await self.get_brand(brand_id)
        if "name" in changes:
            brand.name = clean_name(changes["name"], "Brand")
        if "is_active" in changes:
            brand.is_active = bool(changes["is_active"])
        brand.updated_at = self.clock()
        await self.admin.flush_brand()
        await self.uow.commit()
        return brand

    # --- Bearings ---------------------------------------------------------------------------

    async def search_bearings(
        self,
        *,
        q: str | None = None,
        brand_id: uuid.UUID | None = None,
        supplier_id: uuid.UUID | None = None,
        is_active: bool | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[Bearing], int]:
        """Same search as customers get, but inactive rows are included unless filtered."""
        offset, limit = _page(offset, limit)
        return await self.catalog.search_bearings(
            q=q,
            brand_id=brand_id,
            supplier_id=supplier_id,
            active_only=False,
            is_active=is_active,
            offset=offset,
            limit=limit,
        )

    async def create_bearing(self, number: str, description: str | None = None) -> Bearing:
        display, normalized = clean_bearing_number(number)
        now = self.clock()
        bearing = Bearing(
            id=uuid7(),
            number=display,
            number_normalized=normalized,
            description=_optional_text(description, "description"),
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        await self.admin.add_bearing(bearing)
        await self.uow.commit()
        return bearing

    async def get_bearing(self, bearing_id: uuid.UUID) -> Bearing:
        bearing = await self.admin.get_bearing(bearing_id)
        if bearing is None:
            raise NotFoundError("Bearing not found.")
        return bearing

    async def bearing_detail(self, bearing_id: uuid.UUID) -> tuple[Bearing, list[OptionAdminRow]]:
        bearing = await self.get_bearing(bearing_id)
        options, _ = await self.admin.list_option_rows(bearing_id=bearing.id, offset=0, limit=None)
        return bearing, options

    async def update_bearing(self, bearing_id: uuid.UUID, changes: Mapping[str, object]) -> Bearing:
        _check_fields(changes, BEARING_FIELDS)
        bearing = await self.get_bearing(bearing_id)
        if "number" in changes:
            bearing.number, bearing.number_normalized = clean_bearing_number(changes["number"])
        if "description" in changes:
            bearing.description = _optional_text(changes["description"], "description")
        if "is_active" in changes:
            bearing.is_active = bool(changes["is_active"])
        bearing.updated_at = self.clock()
        await self.admin.flush_bearing()
        await self.uow.commit()
        return bearing

    # --- Options and stock ------------------------------------------------------------------

    async def create_option(
        self,
        *,
        bearing_id: uuid.UUID,
        brand_id: uuid.UUID,
        supplier_id: uuid.UUID | None = None,
        type: str | None = None,
        supplier_part_no: str | None = None,
        city: str | None = None,
        qty: int = 0,
        price: Decimal | None = None,
        admin_id: uuid.UUID | None = None,
    ) -> OptionAdminRow:
        """Creates the option and its stock row in one transaction. The supplier is optional."""
        bearing = await self.get_bearing(bearing_id)
        await self.get_brand(brand_id)
        if supplier_id is not None:
            await self._get_supplier(supplier_id)
        now = self.clock()
        option = BearingOption(
            id=uuid7(),
            bearing_id=bearing.id,
            brand_id=brand_id,
            supplier_id=supplier_id,
            type=_optional_text(type, "type"),
            supplier_part_no=_optional_text(supplier_part_no, "supplier_part_no"),
            city=clean_city(city),
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        stock = OptionStock(
            option_id=option.id,
            qty=check_qty(qty),
            price=check_price(price),
            updated_by=admin_id,
            updated_at=now,
        )
        await self.admin.add_option(option, stock)
        await self.uow.commit()
        return await self.get_option(option.id)

    async def get_option(self, option_id: uuid.UUID) -> OptionAdminRow:
        rows = await self.admin.get_option_rows([option_id])
        if not rows:
            raise NotFoundError("Option not found.")
        return rows[0]

    async def list_options(
        self,
        *,
        bearing_id: uuid.UUID | None = None,
        brand_id: uuid.UUID | None = None,
        supplier_id: uuid.UUID | None = None,
        is_active: bool | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[OptionAdminRow], int]:
        offset, limit = _page(offset, limit)
        return await self.admin.list_option_rows(
            bearing_id=bearing_id,
            brand_id=brand_id,
            supplier_id=supplier_id,
            is_active=is_active,
            offset=offset,
            limit=limit,
        )

    async def update_option(
        self, option_id: uuid.UUID, changes: Mapping[str, object]
    ) -> OptionAdminRow:
        """Changing or removing (None) the supplier is allowed: quotes keep the supplier at
        request time."""
        _check_fields(changes, OPTION_FIELDS)
        option = await self.admin.get_option(option_id)
        if option is None:
            raise NotFoundError("Option not found.")
        if "brand_id" in changes:
            option.brand_id = (await self.get_brand(_as_uuid(changes["brand_id"]))).id
        if "supplier_id" in changes:
            supplier_id = changes["supplier_id"]
            option.supplier_id = (
                None
                if supplier_id is None
                else (await self._get_supplier(_as_uuid(supplier_id))).id
            )
        if "type" in changes:
            option.type = _optional_text(changes["type"], "type")
        if "supplier_part_no" in changes:
            option.supplier_part_no = _optional_text(
                changes["supplier_part_no"], "supplier_part_no"
            )
        if "city" in changes:
            option.city = clean_city(changes["city"])
        if "is_active" in changes:
            option.is_active = bool(changes["is_active"])
        option.updated_at = self.clock()
        await self.admin.flush_option()
        await self.uow.commit()
        return await self.get_option(option.id)

    async def set_stock(
        self,
        option_id: uuid.UUID,
        qty: int | None,
        admin_id: uuid.UUID | None,
        *,
        price: Decimal | None = None,
        set_price: bool = False,
    ) -> OptionAdminRow:
        """Stock and/or price (set_price=True; None clears the price), in one transaction."""
        option = await self.admin.get_option(option_id)
        if option is None:
            raise NotFoundError("Option not found.")
        now = self.clock()
        if qty is not None:
            await self.admin.set_stock(option.id, check_qty(qty), admin_id, now)
        if set_price:
            await self.admin.set_price(option.id, check_price(price), admin_id, now)
        await self.uow.commit()
        return await self.get_option(option.id)

    async def save_entry(
        self,
        *,
        bearing_number: str,
        brand: str,
        supplier_id: uuid.UUID | None = None,
        type: str | None = None,
        city: str | None = None,
        description: str | None = None,
        qty: int | None = None,
        price: Decimal | None = None,
        admin_id: uuid.UUID | None = None,
    ) -> tuple[OptionAdminRow, bool]:
        """One stock-list row typed in by hand, with the import's rules: '6014-2Z NKE' with
        brand NKE is bearing 6014-2Z; a new bearing or brand is created; an option with the same
        bearing, brand, supplier and type is updated (blank fields keep their values).
        Returns (option, created)."""
        brand_name = clean_brand_name(brand)
        if not brand_name:
            raise InvalidInputError("Brand is required.", code="invalid_brand")
        number, normalized = clean_bearing_number(strip_brand_suffix(bearing_number, brand_name))
        type_ = _optional_text(type, "type")
        city_ = clean_city(city)
        description_ = _optional_text(description, "description")
        qty_ = None if qty is None else check_qty(qty)
        price_ = check_price(price)
        if supplier_id is not None:
            await self._get_supplier(supplier_id)
        now = self.clock()

        brand_row = await self.admin.get_brand_by_name(brand_name)
        if brand_row is None:
            brand_row = Brand(
                id=uuid7(),
                name=clean_name(brand_name, "Brand"),
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            await self.admin.add_brand(brand_row)
        elif not brand_row.is_active:
            raise ConflictError(
                f"Brand '{brand_row.name}' is inactive. Activate it first.", code="brand_inactive"
            )

        bearing = await self.admin.get_bearing_by_number(normalized)
        if bearing is None:
            bearing = Bearing(
                id=uuid7(),
                number=number,
                number_normalized=normalized,
                description=description_,
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            await self.admin.add_bearing(bearing)
        elif description_ is not None and description_ != bearing.description:
            bearing.description = description_
            bearing.updated_at = now

        option = await self.admin.find_option(bearing.id, brand_row.id, supplier_id, type_)
        created = option is None
        if option is None:
            option = BearingOption(
                id=uuid7(),
                bearing_id=bearing.id,
                brand_id=brand_row.id,
                supplier_id=supplier_id,
                type=type_,
                city=city_,
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            stock = OptionStock(
                option_id=option.id,
                qty=qty_ or 0,
                price=price_,
                updated_by=admin_id,
                updated_at=now,
            )
            await self.admin.add_option(option, stock)
        else:
            if city_ is not None and city_ != option.city:
                option.city = city_
                option.updated_at = now
                await self.admin.flush_option()
            if qty_ is not None:
                await self.admin.set_stock(option.id, qty_, admin_id, now)
            if price_ is not None:
                await self.admin.set_price(option.id, price_, admin_id, now)
        await self.uow.commit()
        return await self.get_option(option.id), created

    async def _get_supplier(self, supplier_id: uuid.UUID) -> Supplier:
        supplier = await self.suppliers.get(supplier_id)
        if supplier is None:
            raise NotFoundError("Supplier not found.")
        return supplier


def _as_uuid(value: object) -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except ValueError as exc:
        raise InvalidInputError("Invalid id.") from exc
