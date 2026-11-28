"""BR-1 contract (ARCHITECTURE.md §4.3): no customer or public schema can carry stock.

Walks every *CustomerOut / *PublicOut model in app.modules, including nested models, and fails
on any stock-like field name. New customer schemas are covered automatically by the naming
convention.
"""

import importlib
import inspect
import pkgutil
import re
import uuid
from datetime import UTC, datetime
from typing import Any, get_args

from pydantic import BaseModel

import app.modules
from app.modules.catalog.models import Bearing, BearingOption
from app.modules.catalog.repository import OptionRow
from app.modules.catalog.schemas import BearingCustomerOut
from tests.br1 import STOCK_SENTINEL, assert_no_stock_leak

# Price is admin-only too (added 2026-11-25): customers get quotes, never prices.
STOCK_LIKE = re.compile(
    r"stock|qty|quantity|on_?hand|remaining|available_qty|inventory|price|cost", re.I
)
AUDIENCE_SUFFIXES = ("CustomerOut", "PublicOut")
# Fields that match STOCK_LIKE but hold the customer's own input, never a stock level. Keep this
# list short and exact; every entry needs a reason.
ALLOWED_FIELDS = {
    "QuoteCustomerOut.quantity",  # the quantity the customer asked for in their quote request
}


def _all_schema_classes() -> list[type[BaseModel]]:
    found: dict[str, type[BaseModel]] = {}
    for info in pkgutil.walk_packages(app.modules.__path__, prefix="app.modules."):
        module = importlib.import_module(info.name)
        for name, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, BaseModel) and obj.__module__ == module.__name__:
                found[f"{obj.__module__}.{name}"] = obj
    return list(found.values())


def _nested_models(annotation: Any) -> list[type[BaseModel]]:
    """Models inside an annotation: X, list[X], X | None, dict[str, X], ..."""
    if inspect.isclass(annotation) and issubclass(annotation, BaseModel):
        return [annotation]
    return [m for arg in get_args(annotation) for m in _nested_models(arg)]


def _stock_fields(model: type[BaseModel], seen: set[type[BaseModel]]) -> list[str]:
    if model in seen:
        return []
    seen.add(model)
    problems = []
    for name, field in model.model_fields.items():
        qualified = f"{model.__name__}.{name}"
        stock_like = STOCK_LIKE.search(name) or (field.alias and STOCK_LIKE.search(field.alias))
        if stock_like and qualified not in ALLOWED_FIELDS:
            problems.append(qualified)
        for nested in _nested_models(field.annotation):
            problems += _stock_fields(nested, seen)
    return problems


def customer_schemas() -> list[type[BaseModel]]:
    return [c for c in _all_schema_classes() if c.__name__.endswith(AUDIENCE_SUFFIXES)]


def test_customer_schemas_are_discovered() -> None:
    names = {c.__name__ for c in customer_schemas()}
    assert {
        "BearingCustomerOut",
        "BearingOptionCustomerOut",
        "AvailabilityCustomerOut",
        "QuoteCustomerOut",
        "BearingSearchCustomerOut",
        "BearingListingCustomerOut",
    } <= names


def test_no_customer_schema_has_a_stock_like_field() -> None:
    problems = [p for model in customer_schemas() for p in _stock_fields(model, set())]
    assert problems == [], f"BR-1: stock-like fields in customer schemas: {problems}"


def _supplier_fields(model: type[BaseModel], seen: set[type[BaseModel]]) -> list[str]:
    if model in seen:
        return []
    seen.add(model)
    problems = []
    for name, field in model.model_fields.items():
        if "supplier" in name.lower() or "supplier" in (field.alias or "").lower():
            problems.append(f"{model.__name__}.{name}")
        for nested in _nested_models(field.annotation):
            problems += _supplier_fields(nested, seen)
    return problems


def test_no_customer_schema_shows_the_supplier() -> None:
    """Suppliers are internal (changed 2026-10-27): customers never see who supplies what."""
    problems = [p for model in customer_schemas() for p in _supplier_fields(model, set())]
    assert problems == [], f"supplier fields in customer schemas: {problems}"


def test_admin_option_schema_is_caught_by_the_walk() -> None:
    """The check itself works: the admin schema does carry stock."""
    from app.modules.catalog.admin_schemas import BearingDetailAdminOut

    assert "BearingOptionAdminOut.stock" in _stock_fields(BearingDetailAdminOut, set())
    assert "BearingOptionAdminOut.price" in _stock_fields(BearingDetailAdminOut, set())
    assert "BearingOptionAdminOut.supplier" in _supplier_fields(BearingDetailAdminOut, set())


def test_customer_bearing_output_never_contains_seeded_stock() -> None:
    now = datetime(2026, 10, 1, tzinfo=UTC)
    bearing = Bearing(
        id=uuid.uuid4(),
        number="6205-2RS",
        number_normalized="62052RS",
        description=None,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    option = BearingOption(
        id=uuid.uuid4(),
        bearing_id=bearing.id,
        brand_id=uuid.uuid4(),
        supplier_id=uuid.uuid4(),
        type="2RS",
        supplier_part_no=f"P-{STOCK_SENTINEL}",  # admin-only field: must not be shown either
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    out = BearingCustomerOut.from_parts(bearing, [OptionRow(option, "SKF", "KBH")])
    assert_no_stock_leak(out.model_dump_json())
