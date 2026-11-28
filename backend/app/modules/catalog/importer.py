"""Catalog import (FR-ADM-2): parse a CSV/Excel file, validate rows, plan the changes.

Pure functions, no database: CatalogImportService feeds them the current catalog state and
executes the plan. Parsing is CPU-bound, so the service runs it in a thread.

File format: one header row, then one row per bearing option.

    bearing_number (or item), brand   required. A brand that does not exist yet is created.
                                      "6014-2Z NKE" with brand NKE is stored as "6014-2Z":
                                      the stock list writes the brand after the number.
    supplier                          optional; when given it must already exist
    type                              part of the option's identity, e.g. 2RS, ZZ, open
    supplier_part_no, description     optional; blank keeps the current value
    city                              optional, e.g. Lahore; blank keeps the current value
    stock (or quantity)               whole number >= 0; blank keeps the current value
    price                             number >= 0, admin-only; blank keeps the current value
    active                            yes/no; blank keeps the current value (new rows: yes)

An option is identified by (bearing number, brand, supplier, type), where no supplier is a
value of its own: a matching option is updated, otherwise it is created, and a new bearing
number creates the bearing.
"""

import csv
import io
import re
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from openpyxl import load_workbook

from app.core.exceptions import InvalidInputError
from app.modules.catalog.normalize import normalize_bearing_number, normalize_city

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_ROWS = 100_000
MAX_STOCK_QTY = 100_000_000
MAX_REPORTED_ERRORS = 1000
# update_options: leave the option's city as it is (reverting imports from before cities).
KEEP_CITY = "\x00keep-city"

MAX_PRICE = Decimal("9999999999.99")  # numeric(12, 2)
MAX_BRAND_NAME = 200
REQUIRED_COLUMNS = ("bearing_number", "brand")
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "bearing_number": ("bearing_number", "bearing_no", "number", "bearing", "item"),
    "brand": ("brand",),
    "supplier": ("supplier",),
    "type": ("type",),
    "supplier_part_no": ("supplier_part_no", "part_no", "supplier_part_number"),
    "city": ("city", "location"),
    "stock": ("stock", "qty", "quantity"),
    "description": ("description",),
    "price": ("price", "unit_price", "rate"),
    "active": ("active", "is_active"),
}
_HEADER_TO_COLUMN = {alias: col for col, aliases in COLUMN_ALIASES.items() for alias in aliases}
MAX_LENGTHS = {
    "bearing_number": 64,
    "type": 50,
    "supplier_part_no": 100,
    "city": 100,
    "description": 500,
}
_TRUE = frozenset({"yes", "y", "true", "1", "active"})
_FALSE = frozenset({"no", "n", "false", "0", "inactive"})
_WHOLE_NUMBER = re.compile(r"^\d+(\.0+)?$")


# --- Parsing -----------------------------------------------------------------------------


@dataclass(frozen=True)
class RawRow:
    """One data row: file line number and the text of each known column ('' when blank)."""

    line: int
    values: dict[str, str]

    def to_json(self) -> dict[str, Any]:
        return {"line": self.line, "values": self.values}

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> "RawRow":
        return cls(line=int(data["line"]), values=dict(data["values"]))


def _cell_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        # Excel stores 6205 as 6205.0; str() would turn it into bearing "62050".
        return str(int(value)) if value.is_integer() else repr(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    return " ".join(str(value).split())


def _header_key(value: object) -> str:
    return re.sub(r"[\s\-.]+", "_", _cell_text(value).lower()).strip("_")


def _read_csv(data: bytes) -> list[list[object]]:
    try:
        text = data.decode("utf-8-sig")  # Excel writes a BOM
    except UnicodeDecodeError as exc:
        raise InvalidInputError(
            "The CSV file is not UTF-8. Save it as 'CSV UTF-8' and try again.",
            code="import_bad_encoding",
        ) from exc
    try:
        dialect: type[csv.Dialect] | csv.Dialect = csv.Sniffer().sniff(
            text[:4096], delimiters=",;\t"
        )
    except csv.Error:
        dialect = csv.excel
    return [list(row) for row in csv.reader(io.StringIO(text), dialect)]


def _read_xlsx(data: bytes) -> list[list[object]]:
    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:
        raise InvalidInputError(
            "The Excel file could not be read.", code="import_unreadable"
        ) from exc
    try:
        sheet = workbook.worksheets[0]
        # Read-only mode trusts the stored sheet size, which some non-Excel exporters write
        # wrongly (e.g. "A1"); recompute it from the data instead.
        sheet.reset_dimensions()
        rows: list[list[object]] = []
        for row in sheet.iter_rows(values_only=True):
            rows.append(list(row))
            if len(rows) > MAX_ROWS + 1:
                break
        return rows
    finally:
        workbook.close()


def parse_catalog_file(data: bytes, filename: str) -> list[RawRow]:
    if len(data) > MAX_FILE_BYTES:
        raise InvalidInputError(
            f"The file is larger than {MAX_FILE_BYTES // (1024 * 1024)} MB.",
            code="import_too_large",
        )
    extension = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if extension == "csv":
        table = _read_csv(data)
    elif extension in ("xlsx", "xlsm"):
        table = _read_xlsx(data)
    else:
        raise InvalidInputError("Upload a .csv or .xlsx file.", code="import_unsupported_format")

    if not table:
        raise InvalidInputError("The file is empty.", code="import_empty")
    header = [_header_key(cell) for cell in table[0]]
    unknown = sorted({h for h in header if h and h not in _HEADER_TO_COLUMN})
    if unknown:
        raise InvalidInputError(
            f"Unknown column(s): {', '.join(unknown)}. Allowed: {', '.join(COLUMN_ALIASES)}.",
            code="import_unknown_columns",
        )
    positions: dict[str, int] = {}
    for index, key in enumerate(header):
        if not key:
            continue
        column = _HEADER_TO_COLUMN[key]
        if column in positions:
            raise InvalidInputError(
                f"Column '{column}' appears more than once.", code="import_duplicate_column"
            )
        positions[column] = index
    missing = [c for c in REQUIRED_COLUMNS if c not in positions]
    if missing:
        raise InvalidInputError(
            f"Missing required column(s): {', '.join(missing)}.", code="import_missing_columns"
        )

    rows: list[RawRow] = []
    for line, cells in enumerate(table[1:], start=2):
        values = {
            column: _cell_text(cells[index]) if index < len(cells) else ""
            for column, index in positions.items()
        }
        if not any(values.values()):
            continue  # blank line
        rows.append(RawRow(line=line, values=values))
        if len(rows) > MAX_ROWS:
            raise InvalidInputError(
                f"The file has more than {MAX_ROWS} rows. Split it into smaller files.",
                code="import_too_many_rows",
            )
    if not rows:
        raise InvalidInputError("The file has no data rows.", code="import_empty")
    return rows


# --- Validation --------------------------------------------------------------------------


@dataclass(frozen=True)
class NamedRef:
    """A brand or supplier, looked up by name."""

    id: uuid.UUID
    name: str
    is_active: bool


@dataclass(frozen=True)
class RowError:
    line: int
    column: str | None
    message: str

    def to_json(self) -> dict[str, Any]:
        return {"line": self.line, "column": self.column, "message": self.message}


# (number_normalized, brand, supplier, type); supplier None: the option has no supplier.
type OptionKey = tuple[str, uuid.UUID, uuid.UUID | None, str]


@dataclass(frozen=True)
class ValidRow:
    line: int
    number: str
    number_normalized: str
    brand_id: uuid.UUID
    supplier_id: uuid.UUID | None
    type: str | None
    supplier_part_no: str | None
    city: str | None
    description: str | None
    qty: int | None
    is_active: bool | None
    price: Decimal | None = None

    @property
    def key(self) -> OptionKey:
        return (self.number_normalized, self.brand_id, self.supplier_id, self.type or "")


def name_index(refs: Sequence[NamedRef]) -> dict[str, NamedRef]:
    """Case-insensitive, like the citext name columns."""
    return {ref.name.lower(): ref for ref in refs}


def clean_brand_name(value: str) -> str:
    return " ".join(value.split())


def new_brand_refs(
    rows: Sequence[RawRow], brands: Mapping[str, NamedRef], new_id: Callable[[], uuid.UUID]
) -> list[NamedRef]:
    """Brands named in the file that do not exist yet, in file order, one per name. The import
    creates them; add them to the index before validate_rows."""
    created: dict[str, NamedRef] = {}
    for row in rows:
        name = clean_brand_name(row.values.get("brand", ""))
        key = name.lower()
        if not name or len(name) > MAX_BRAND_NAME or key in brands or key in created:
            continue
        created[key] = NamedRef(new_id(), name, True)
    return list(created.values())


def strip_brand_suffix(number: str, brand: str) -> str:
    """'6014-2Z NKE' with brand 'NKE' -> '6014-2Z'. Only a whole last word equal to the brand
    (ignoring case) is removed, and never the whole number."""
    head, _, last = number.rpartition(" ")
    brand = clean_brand_name(brand)
    if head.strip() and brand and last.lower() == brand.lower():
        return head.strip()
    return number


def validate_rows(
    rows: Sequence[RawRow],
    brands: Mapping[str, NamedRef],
    suppliers: Mapping[str, NamedRef],
) -> tuple[list[ValidRow], list[RowError]]:
    """`brands` and `suppliers` are keyed by lower-cased name (see name_index)."""
    valid: list[ValidRow] = []
    errors: list[RowError] = []
    first_line_for_key: dict[OptionKey, int] = {}

    for row in rows:
        row_errors: list[RowError] = []

        def error(
            column: str | None,
            message: str,
            _errors: list[RowError] = row_errors,
            _line: int = row.line,
        ) -> None:
            _errors.append(RowError(line=_line, column=column, message=message))

        values = row.values
        for column, limit in MAX_LENGTHS.items():
            if len(values.get(column, "")) > limit:
                error(column, f"Longer than {limit} characters.")

        number = strip_brand_suffix(values.get("bearing_number", ""), values.get("brand", ""))
        number_normalized = normalize_bearing_number(number)
        if not number:
            error("bearing_number", "Bearing number is required.")
        elif not number_normalized:
            error("bearing_number", "Bearing number must contain letters or digits.")

        brand = _resolve(values.get("brand", ""), brands, "brand", "Brand", error)
        supplier_name = values.get("supplier", "")
        supplier = (
            _resolve(supplier_name, suppliers, "supplier", "Supplier", error)
            if supplier_name
            else None
        )
        qty = _parse_qty(values.get("stock", ""), error)
        price = _parse_price(values.get("price", ""), error)
        is_active = _parse_active(values.get("active", ""), error)

        if row_errors or brand is None or (supplier_name and supplier is None):
            errors.extend(row_errors)
            continue
        parsed = ValidRow(
            line=row.line,
            number=number,
            number_normalized=number_normalized,
            brand_id=brand.id,
            supplier_id=supplier.id if supplier else None,
            type=values.get("type") or None,
            supplier_part_no=values.get("supplier_part_no") or None,
            city=normalize_city(values.get("city")),
            description=values.get("description") or None,
            qty=qty,
            is_active=is_active,
            price=price,
        )
        first_line = first_line_for_key.setdefault(parsed.key, row.line)
        if first_line != row.line:
            errors.append(
                RowError(
                    line=row.line,
                    column=None,
                    message=f"Same bearing, brand, supplier and type as line {first_line}.",
                )
            )
            continue
        valid.append(parsed)
    return valid, errors


def _resolve(
    name: str,
    refs: Mapping[str, NamedRef],
    column: str,
    label: str,
    error: Callable[[str | None, str], None],
) -> NamedRef | None:
    if not name:
        error(column, f"{label} is required.")
        return None
    ref = refs.get(name.lower())
    if ref is None:
        error(column, f"{label} '{name}' does not exist. Create it first.")
        return None
    if not ref.is_active:
        error(column, f"{label} '{ref.name}' is inactive.")
        return None
    return ref


def _parse_qty(text: str, error: Callable[[str | None, str], None]) -> int | None:
    if not text:
        return None
    if not _WHOLE_NUMBER.match(text):
        error("stock", "Stock must be a whole number, 0 or more.")
        return None
    qty = int(text.split(".", 1)[0])
    if qty > MAX_STOCK_QTY:
        error("stock", f"Stock must be at most {MAX_STOCK_QTY}.")
        return None
    return qty


def _parse_price(text: str, error: Callable[[str | None, str], None]) -> Decimal | None:
    if not text:
        return None
    try:
        price: Decimal | None = Decimal(text.replace(",", ""))
    except InvalidOperation:
        price = None
    if price is None or not price.is_finite() or price < 0:
        error("price", "Price must be a number, 0 or more.")
        return None
    price = price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if price > MAX_PRICE:
        error("price", f"Price must be at most {MAX_PRICE}.")
        return None
    return price


def _parse_active(text: str, error: Callable[[str | None, str], None]) -> bool | None:
    if not text:
        return None
    value = text.lower()
    if value in _TRUE:
        return True
    if value in _FALSE:
        return False
    error("active", "Active must be yes or no.")
    return None


# --- Planning ----------------------------------------------------------------------------


@dataclass(frozen=True)
class BearingState:
    id: uuid.UUID
    description: str | None


@dataclass(frozen=True)
class OptionState:
    id: uuid.UUID
    supplier_part_no: str | None
    is_active: bool
    qty: int | None  # None: no option_stock row
    city: str | None = None
    price: Decimal | None = None


# (bearing, brand, supplier, type); supplier None: the option has no supplier.
type ExistingOptionKey = tuple[uuid.UUID, uuid.UUID, uuid.UUID | None, str]


@dataclass(frozen=True)
class BearingChange:
    id: uuid.UUID
    description: str | None
    old_description: str | None


@dataclass(frozen=True)
class OptionChange:
    id: uuid.UUID
    supplier_part_no: str | None
    is_active: bool
    old_supplier_part_no: str | None
    old_is_active: bool
    city: str | None = None
    old_city: str | None = None


@dataclass(frozen=True)
class StockChange:
    option_id: uuid.UUID
    qty: int
    old_qty: int | None  # None: there was no option_stock row


@dataclass(frozen=True)
class PriceChange:
    option_id: uuid.UUID
    price: Decimal
    old_price: Decimal | None


@dataclass
class ImportPlan:
    new_bearings: list[dict[str, Any]] = field(default_factory=list)
    bearing_changes: list[BearingChange] = field(default_factory=list)
    new_options: list[dict[str, Any]] = field(default_factory=list)
    option_changes: list[OptionChange] = field(default_factory=list)
    stock_changes: list[StockChange] = field(default_factory=list)
    price_changes: list[PriceChange] = field(default_factory=list)
    new_brands: list[NamedRef] = field(default_factory=list)
    unchanged: int = 0

    def summary(self) -> dict[str, int]:
        return {
            "brands_created": len(self.new_brands),
            "bearings_created": len(self.new_bearings),
            "bearings_updated": len(self.bearing_changes),
            "options_created": len(self.new_options),
            "options_updated": len(self.option_changes),
            "stock_updated": len(self._existing_stock_changes()),
            "prices_updated": len(self._existing_price_changes()),
            "unchanged": self.unchanged,
        }

    def snapshot(self) -> dict[str, Any]:
        """What revert needs: the rows this plan created, and the values it replaced."""
        return {
            "created_brand_ids": [str(b.id) for b in self.new_brands],
            "created_bearing_ids": [str(b["id"]) for b in self.new_bearings],
            "created_option_ids": [str(o["id"]) for o in self.new_options],
            "bearings": [
                {"id": str(c.id), "description": c.old_description} for c in self.bearing_changes
            ],
            "options": [
                {
                    "id": str(c.id),
                    "supplier_part_no": c.old_supplier_part_no,
                    "is_active": c.old_is_active,
                    "city": c.old_city,
                }
                for c in self.option_changes
            ],
            "stock": [
                {"option_id": str(c.option_id), "qty": c.old_qty}
                for c in self._existing_stock_changes()
            ],
            "prices": [
                {
                    "option_id": str(c.option_id),
                    "price": None if c.old_price is None else str(c.old_price),
                }
                for c in self._existing_price_changes()
            ],
        }

    def _existing_stock_changes(self) -> list[StockChange]:
        """Stock changes of options that existed before this import."""
        new_ids = {o["id"] for o in self.new_options}
        return [c for c in self.stock_changes if c.option_id not in new_ids]

    def _existing_price_changes(self) -> list[PriceChange]:
        new_ids = {o["id"] for o in self.new_options}
        return [c for c in self.price_changes if c.option_id not in new_ids]


def plan_import(
    rows: Sequence[ValidRow],
    bearings: Mapping[str, BearingState],
    options: Mapping[ExistingOptionKey, OptionState],
    new_id: Callable[[], uuid.UUID],
) -> ImportPlan:
    """`bearings` is keyed by number_normalized; `options` by (bearing, brand, supplier, type)
    and covers every option of the bearings in `bearings`."""
    plan = ImportPlan()
    new_bearings: dict[str, dict[str, Any]] = {}
    bearing_changes: dict[uuid.UUID, BearingChange] = {}

    for row in rows:
        existing_bearing = bearings.get(row.number_normalized)
        if existing_bearing is not None:
            bearing_id = existing_bearing.id
            if row.description is not None:
                previous = bearing_changes.get(bearing_id)
                old = previous.old_description if previous else existing_bearing.description
                bearing_changes[bearing_id] = BearingChange(bearing_id, row.description, old)
        else:
            new_bearing = new_bearings.get(row.number_normalized)
            if new_bearing is None:
                new_bearing = {
                    "id": new_id(),
                    "number": row.number,
                    "number_normalized": row.number_normalized,
                    "description": row.description,
                }
                new_bearings[row.number_normalized] = new_bearing
            elif row.description is not None:
                new_bearing["description"] = row.description
            bearing_id = new_bearing["id"]

        key = (bearing_id, row.brand_id, row.supplier_id, row.type or "")
        option = options.get(key) if existing_bearing is not None else None
        if option is None:
            option_id = new_id()
            plan.new_options.append(
                {
                    "id": option_id,
                    "bearing_id": bearing_id,
                    "brand_id": row.brand_id,
                    "supplier_id": row.supplier_id,
                    "type": row.type,
                    "supplier_part_no": row.supplier_part_no,
                    "city": row.city,
                    "is_active": True if row.is_active is None else row.is_active,
                }
            )
            plan.stock_changes.append(StockChange(option_id, row.qty or 0, None))
            if row.price is not None:
                plan.price_changes.append(PriceChange(option_id, row.price, None))
            continue

        changed = False
        part_no = option.supplier_part_no if row.supplier_part_no is None else row.supplier_part_no
        is_active = option.is_active if row.is_active is None else row.is_active
        city = option.city if row.city is None else row.city
        if (part_no, is_active, city) != (option.supplier_part_no, option.is_active, option.city):
            plan.option_changes.append(
                OptionChange(
                    option.id,
                    part_no,
                    is_active,
                    option.supplier_part_no,
                    option.is_active,
                    city=city,
                    old_city=option.city,
                )
            )
            changed = True
        if row.qty is not None and row.qty != option.qty:
            plan.stock_changes.append(StockChange(option.id, row.qty, option.qty))
            changed = True
        if row.price is not None and row.price != option.price:
            plan.price_changes.append(PriceChange(option.id, row.price, option.price))
            changed = True
        if not changed:
            plan.unchanged += 1

    plan.new_bearings = list(new_bearings.values())
    plan.bearing_changes = [
        c for c in bearing_changes.values() if c.description != c.old_description
    ]
    return plan
