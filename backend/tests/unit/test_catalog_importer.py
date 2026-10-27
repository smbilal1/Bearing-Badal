"""Normaliser, file parsing, row validation and change planning: pure functions, no database."""

import io
import uuid
from collections.abc import Callable, Iterator

import pytest
from openpyxl import Workbook

from app.core.exceptions import InvalidInputError
from app.modules.catalog.importer import (
    MAX_STOCK_QTY,
    BearingState,
    NamedRef,
    OptionState,
    RawRow,
    ValidRow,
    name_index,
    parse_catalog_file,
    plan_import,
    validate_rows,
)
from app.modules.catalog.normalize import normalize_bearing_number

SKF = NamedRef(uuid.uuid4(), "SKF", True)
FAG = NamedRef(uuid.uuid4(), "FAG", True)
OLD_BRAND = NamedRef(uuid.uuid4(), "OldBrand", False)
KBH = NamedRef(uuid.uuid4(), "Karachi Bearing House", True)
BRANDS = name_index([SKF, FAG, OLD_BRAND])
SUPPLIERS = name_index([KBH])


# --- Normaliser --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("6205-2RS", "62052RS"),
        ("6205 2rs", "62052RS"),
        (" 6205.2Rs ", "62052RS"),
        ("6205/2RS-C3", "62052RSC3"),
        ("6205", "6205"),
        ("--", ""),
    ],
)
def test_normalize_bearing_number(raw: str, expected: str) -> None:
    assert normalize_bearing_number(raw) == expected


# --- Parsing -----------------------------------------------------------------------------


def csv_bytes(text: str, *, bom: bool = False) -> bytes:
    return (b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8")


def xlsx_bytes(rows: list[list[object]]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_parse_csv_with_bom_aliases_and_blank_lines() -> None:
    data = csv_bytes(
        "Bearing No,Brand,Supplier,Type,Qty\n6205-2RS,SKF,Karachi Bearing House,2RS,10\n,,,,\n",
        bom=True,
    )
    rows = parse_catalog_file(data, "catalog.CSV")
    assert rows == [
        RawRow(
            line=2,
            values={
                "bearing_number": "6205-2RS",
                "brand": "SKF",
                "supplier": "Karachi Bearing House",
                "type": "2RS",
                "stock": "10",
            },
        )
    ]


def test_parse_semicolon_csv() -> None:
    data = csv_bytes("bearing_number;brand;supplier\n6205;SKF;KBH\n")
    assert parse_catalog_file(data, "c.csv")[0].values["supplier"] == "KBH"


def test_parse_xlsx_keeps_numeric_bearing_numbers_intact() -> None:
    """Excel stores 6205 as the float 6205.0; it must not become bearing '62050'."""
    data = xlsx_bytes(
        [
            ["bearing_number", "brand", "supplier", "stock", "active"],
            [6205, "SKF", "KBH", 10.0, True],
            ["6206-ZZ", "FAG", "KBH", None, None],
        ]
    )
    rows = parse_catalog_file(data, "catalog.xlsx")
    assert rows[0].values == {
        "bearing_number": "6205",
        "brand": "SKF",
        "supplier": "KBH",
        "stock": "10",
        "active": "yes",
    }
    assert rows[1].values["stock"] == ""


@pytest.mark.parametrize(
    ("data", "filename", "code"),
    [
        (b"bearing_number,brand,supplier\n", "c.csv", "import_empty"),
        (b"", "c.csv", "import_empty"),
        (b"bearing_number,brand\n6205,SKF\n", "c.csv", "import_missing_columns"),
        (
            b"bearing_number,brand,supplier,stok\n6205,SKF,KBH,1\n",
            "c.csv",
            "import_unknown_columns",
        ),
        (b"bearing_number,number,brand,supplier\n", "c.csv", "import_duplicate_column"),
        (b"anything", "c.xls", "import_unsupported_format"),
        (b"not a zip", "c.xlsx", "import_unreadable"),
        ("bearing_number,brand\n6205,SKF\n".encode("utf-16"), "c.csv", "import_bad_encoding"),
    ],
)
def test_parse_rejects_bad_files(data: bytes, filename: str, code: str) -> None:
    with pytest.raises(InvalidInputError) as exc:
        parse_catalog_file(data, filename)
    assert exc.value.code == code


def test_parse_rejects_oversized_files(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.modules.catalog.importer.MAX_FILE_BYTES", 10)
    with pytest.raises(InvalidInputError) as exc:
        parse_catalog_file(b"bearing_number,brand,supplier\n", "c.csv")
    assert exc.value.code == "import_too_large"


def test_parse_rejects_too_many_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.modules.catalog.importer.MAX_ROWS", 2)
    data = csv_bytes("bearing_number,brand,supplier\n" + "6205,SKF,KBH\n" * 3)
    with pytest.raises(InvalidInputError) as exc:
        parse_catalog_file(data, "c.csv")
    assert exc.value.code == "import_too_many_rows"


# --- Validation --------------------------------------------------------------------------


def raw(line: int = 2, /, **values: str) -> RawRow:
    base = {"bearing_number": "6205-2RS", "brand": "SKF", "supplier": "Karachi Bearing House"}
    return RawRow(line=line, values={**base, **values})


def test_valid_row_resolves_names_case_insensitively() -> None:
    valid, errors = validate_rows(
        [raw(brand="skf", supplier="KARACHI BEARING HOUSE", stock="7", active="No", type="2RS")],
        BRANDS,
        SUPPLIERS,
    )
    assert errors == []
    row = valid[0]
    assert (row.number, row.number_normalized) == ("6205-2RS", "62052RS")
    assert (row.brand_id, row.supplier_id, row.qty, row.is_active, row.type) == (
        SKF.id,
        KBH.id,
        7,
        False,
        "2RS",
    )


@pytest.mark.parametrize(
    ("values", "column"),
    [
        ({"bearing_number": ""}, "bearing_number"),
        ({"bearing_number": "--"}, "bearing_number"),
        ({"brand": "Unknown"}, "brand"),
        ({"brand": "OldBrand"}, "brand"),
        ({"supplier": ""}, "supplier"),
        ({"stock": "-1"}, "stock"),
        ({"stock": "1.5"}, "stock"),
        ({"stock": "1,000"}, "stock"),
        ({"stock": str(MAX_STOCK_QTY + 1)}, "stock"),
        ({"active": "maybe"}, "active"),
        ({"type": "x" * 51}, "type"),
    ],
)
def test_invalid_rows_report_the_column(values: dict[str, str], column: str) -> None:
    valid, errors = validate_rows([raw(**values)], BRANDS, SUPPLIERS)
    assert valid == []
    assert [e.column for e in errors] == [column]
    assert errors[0].line == 2


def test_whole_number_with_decimal_zero_is_accepted() -> None:
    valid, _ = validate_rows([raw(stock="10.0")], BRANDS, SUPPLIERS)
    assert valid[0].qty == 10


def test_formatting_variants_of_one_option_are_duplicates() -> None:
    valid, errors = validate_rows(
        [raw(2), raw(3, bearing_number="6205 2rs"), raw(4, type="ZZ")],
        BRANDS,
        SUPPLIERS,
    )
    assert [r.line for r in valid] == [2, 4]
    assert errors[0].line == 3 and "line 2" in errors[0].message


# --- Planning ----------------------------------------------------------------------------


def ids() -> Callable[[], uuid.UUID]:
    counter: Iterator[int] = iter(range(1, 10_000))
    return lambda: uuid.UUID(int=next(counter))


def valid_row(**overrides: object) -> ValidRow:
    values: dict[str, object] = {
        "line": 2,
        "number": "6205-2RS",
        "number_normalized": "62052RS",
        "brand_id": SKF.id,
        "supplier_id": KBH.id,
        "type": "2RS",
        "supplier_part_no": None,
        "city": None,
        "description": None,
        "qty": None,
        "is_active": None,
    }
    values.update(overrides)
    return ValidRow(**values)  # type: ignore[arg-type]


def test_plan_creates_bearing_option_and_stock() -> None:
    plan = plan_import([valid_row(qty=5, description="Deep groove")], {}, {}, ids())
    assert plan.new_bearings == [
        {
            "id": uuid.UUID(int=1),
            "number": "6205-2RS",
            "number_normalized": "62052RS",
            "description": "Deep groove",
        }
    ]
    assert plan.new_options[0]["bearing_id"] == uuid.UUID(int=1)
    assert plan.new_options[0]["is_active"] is True
    assert [(s.option_id, s.qty, s.old_qty) for s in plan.stock_changes] == [
        (uuid.UUID(int=2), 5, None)
    ]
    assert plan.summary() == {
        "bearings_created": 1,
        "bearings_updated": 0,
        "options_created": 1,
        "options_updated": 0,
        "stock_updated": 0,
        "unchanged": 0,
    }
    snapshot = plan.snapshot()
    assert snapshot["created_bearing_ids"] == [str(uuid.UUID(int=1))]
    assert snapshot["created_option_ids"] == [str(uuid.UUID(int=2))]
    assert snapshot["stock"] == []  # stock of created options is not restored on revert


def test_plan_two_options_of_one_new_bearing_share_it() -> None:
    plan = plan_import([valid_row(), valid_row(line=3, type="ZZ")], {}, {}, ids())
    assert len(plan.new_bearings) == 1
    assert {o["bearing_id"] for o in plan.new_options} == {plan.new_bearings[0]["id"]}


def test_plan_updates_only_what_changed_and_keeps_blank_fields() -> None:
    bearing_id, option_id = uuid.uuid4(), uuid.uuid4()
    bearings = {"62052RS": BearingState(bearing_id, "old description")}
    options = {
        (bearing_id, SKF.id, KBH.id, "2RS"): OptionState(option_id, "P-1", True, 10),
    }
    plan = plan_import(
        [valid_row(qty=3, is_active=False, description="new description")],
        bearings,
        options,
        ids(),
    )
    assert plan.new_bearings == [] and plan.new_options == []
    assert [(c.id, c.supplier_part_no, c.is_active) for c in plan.option_changes] == [
        (option_id, "P-1", False)
    ]
    assert [(s.qty, s.old_qty) for s in plan.stock_changes] == [(3, 10)]
    assert plan.summary()["stock_updated"] == 1
    assert plan.snapshot() == {
        "created_bearing_ids": [],
        "created_option_ids": [],
        "bearings": [{"id": str(bearing_id), "description": "old description"}],
        "options": [
            {"id": str(option_id), "supplier_part_no": "P-1", "is_active": True, "city": None}
        ],
        "stock": [{"option_id": str(option_id), "qty": 10}],
    }


def test_plan_counts_unchanged_rows() -> None:
    bearing_id, option_id = uuid.uuid4(), uuid.uuid4()
    plan = plan_import(
        [valid_row(qty=10, is_active=True)],
        {"62052RS": BearingState(bearing_id, None)},
        {(bearing_id, SKF.id, KBH.id, "2RS"): OptionState(option_id, None, True, 10)},
        ids(),
    )
    assert plan.summary()["unchanged"] == 1
    assert plan.option_changes == [] and plan.stock_changes == []


def test_plan_creates_stock_row_for_existing_option_without_one() -> None:
    bearing_id, option_id = uuid.uuid4(), uuid.uuid4()
    plan = plan_import(
        [valid_row(qty=0)],
        {"62052RS": BearingState(bearing_id, None)},
        {(bearing_id, SKF.id, KBH.id, "2RS"): OptionState(option_id, None, True, None)},
        ids(),
    )
    assert [(s.qty, s.old_qty) for s in plan.stock_changes] == [(0, None)]
    assert plan.snapshot()["stock"] == [{"option_id": str(option_id), "qty": None}]
