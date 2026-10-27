"""Demo catalog for testing the app (python -m app.cli seed-demo). Not for production.

Creates a few brands, one demo supplier and bearings in several cities, with stock, so a
tester can search, filter by brand and city, check availability and request quotes. Some
options have little or no stock to try the "not available, we can order it" path.

Safe to run again: existing brands, bearings and options are reused; stock is reset to the
values below.
"""

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import container
from app.modules.catalog.models import Bearing, BearingOption, Brand
from app.modules.catalog.normalize import normalize_bearing_number
from app.modules.suppliers.models import Supplier

DEMO_SUPPLIER = "Demo Supplier"
BRANDS = ("SKF", "FAG", "NSK", "NTN", "Timken")

# (bearing number, description, [(brand, type, city, stock), ...])
BEARINGS: list[tuple[str, str, list[tuple[str, str | None, str, int]]]] = [
    (
        "6205-2RS",
        "Deep groove ball bearing, sealed",
        [
            ("SKF", "2RS", "Lahore", 120),
            ("FAG", "2RS", "Karachi", 40),
            ("NSK", "2RS", "Islamabad", 0),
        ],
    ),
    (
        "6205-ZZ",
        "Deep groove ball bearing, shielded",
        [("SKF", "ZZ", "Lahore", 60), ("NTN", "ZZ", "Faisalabad", 15)],
    ),
    (
        "6203-2RS",
        "Deep groove ball bearing, sealed",
        [("SKF", "2RS", "Karachi", 200), ("NSK", "2RS", "Lahore", 8)],
    ),
    (
        "6301",
        "Deep groove ball bearing, open",
        [("FAG", None, "Lahore", 25), ("NTN", None, "Karachi", 0)],
    ),
    ("6004-2RS", "Deep groove ball bearing", [("SKF", "2RS", "Islamabad", 75)]),
    (
        "608-ZZ",
        "Miniature ball bearing",
        [("NSK", "ZZ", "Karachi", 500), ("FAG", "ZZ", "Lahore", 300)],
    ),
    (
        "22210-E",
        "Spherical roller bearing",
        [("SKF", "E", "Lahore", 6), ("FAG", "E1", "Karachi", 3)],
    ),
    (
        "30205",
        "Tapered roller bearing",
        [("Timken", None, "Faisalabad", 30), ("NTN", None, "Lahore", 12)],
    ),
    ("NU208-ECP", "Cylindrical roller bearing", [("SKF", "ECP", "Karachi", 10)]),
    ("6806-2RS", "Thin section ball bearing", [("NSK", "2RS", "Islamabad", 45)]),
    ("UCP205", "Pillow block bearing unit", [("NTN", None, "Faisalabad", 20)]),
    ("7205-B", "Angular contact ball bearing", [("FAG", "B", "Lahore", 0)]),
]


@dataclass
class SeedResult:
    created_options: int = 0
    existing_options: int = 0


async def seed_demo_catalog(session: AsyncSession) -> SeedResult:
    catalog = container.build_catalog_admin_service(session)
    suppliers = container.build_supplier_admin_service(session)
    result = SeedResult()

    brand_ids = {}
    for name in BRANDS:
        brand = (
            await session.execute(select(Brand).where(func.lower(Brand.name) == name.lower()))
        ).scalar_one_or_none() or await catalog.create_brand(name)
        brand_ids[name] = brand.id

    supplier = (
        await session.execute(select(Supplier).where(Supplier.name == DEMO_SUPPLIER))
    ).scalar_one_or_none()
    if supplier is None:
        supplier, _ = await suppliers.create(name=DEMO_SUPPLIER, notes="Demo data for testing")

    for number, description, options in BEARINGS:
        bearing = (
            await session.execute(
                select(Bearing).where(Bearing.number_normalized == normalize_bearing_number(number))
            )
        ).scalar_one_or_none() or await catalog.create_bearing(number, description)
        for brand_name, type_, city, stock in options:
            existing = (
                await session.execute(
                    select(BearingOption).where(
                        BearingOption.bearing_id == bearing.id,
                        BearingOption.brand_id == brand_ids[brand_name],
                        BearingOption.supplier_id == supplier.id,
                        func.coalesce(BearingOption.type, "") == (type_ or ""),
                    )
                )
            ).scalar_one_or_none()
            if existing is None:
                await catalog.create_option(
                    bearing_id=bearing.id,
                    brand_id=brand_ids[brand_name],
                    supplier_id=supplier.id,
                    type=type_,
                    city=city,
                    qty=stock,
                )
                result.created_options += 1
            else:
                await catalog.update_option(existing.id, {"city": city, "is_active": True})
                await catalog.set_stock(existing.id, stock, None)
                result.existing_options += 1
    return result
