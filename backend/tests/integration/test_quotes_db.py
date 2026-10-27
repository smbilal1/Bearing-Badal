"""Availability, quotes and outbox behaviour only Postgres can prove: the stock comparison in
SQL, the reference sequence, the idempotency unique constraint, the outbox lease and partial
unique index, and BR-1 / BR-5 on the real read paths.

Every test runs in a rolled-back transaction (see conftest.db). Quote references come from a
sequence, which a rollback does not rewind, so tests never assert exact reference numbers.
"""

import re
import uuid
from typing import Any

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from uuid_utils.compat import uuid7

from app import container
from app.core.config import Settings
from app.core.exceptions import ConflictError, NotFoundError
from app.integrations.email.base import EmailSendError
from app.integrations.email.fake import FakeEmailSender
from app.modules.availability.models import AvailabilityCheck
from app.modules.availability.repository import AvailabilityRepository
from app.modules.notifications.models import OutboxMessage
from app.modules.quotes.models import QuoteStatusHistory
from app.modules.quotes.repository import QuoteRepository
from app.modules.quotes.schemas import QuoteCustomerOut
from app.modules.suppliers.admin_service import NewSupplierEmail
from tests.br1 import STOCK_SENTINEL, assert_no_stock_leak

pytestmark = pytest.mark.integration


async def seed(db: AsyncSession, settings: Settings) -> dict[str, Any]:
    catalog = container.build_catalog_admin_service(db)
    suppliers = container.build_supplier_admin_service(db)
    customers = container.build_customer_admin_service(db, settings)
    admins = container.build_admin_account_service(db)
    brand = await catalog.create_brand("QTest SKF")
    supplier, _ = await suppliers.create(
        name="QTest Supplier", emails=[NewSupplierEmail(email="rfq@qtest.example")]
    )
    bearing = await catalog.create_bearing("QT-6205-2RS")
    option = await catalog.create_option(
        bearing_id=bearing.id,
        brand_id=brand.id,
        supplier_id=supplier.id,
        type="2RS",
        qty=STOCK_SENTINEL,
    )
    a, _ = await customers.create(email="qtest.a@example.com", company_name="QTest A")
    b, _ = await customers.create(email="qtest.b@example.com", company_name="QTest B")
    admin = await admins.create(
        email="qtest.admin@example.com", full_name="Q", password="admin password 1", role="admin"
    )
    return {"option": option.option, "a": a, "b": b, "admin": admin, "supplier": supplier}


def settings_with_inbox(settings: Settings) -> Settings:
    return settings.model_copy(update={"business_inbox_email": "sales@qtest.example"})


async def test_stock_comparison_and_missing_row(
    db: AsyncSession, integration_settings: Settings
) -> None:
    ids = await seed(db, integration_settings)
    repo = AvailabilityRepository(db)
    assert await repo.has_stock(ids["option"].id, STOCK_SENTINEL) is True
    assert await repo.has_stock(ids["option"].id, STOCK_SENTINEL + 1) is False
    assert await repo.has_stock(uuid.uuid4(), 1) is False  # no row: not available


async def test_brand_filter_list(db: AsyncSession, integration_settings: Settings) -> None:
    await seed(db, integration_settings)
    catalog = container.build_catalog_admin_service(db)
    await catalog.create_brand("QTest Empty")  # no options: not offered
    names = [b.name for b in await container.build_catalog_service(db).brands()]
    assert "QTest SKF" in names and "QTest Empty" not in names


async def test_create_quote_end_to_end(db: AsyncSession, integration_settings: Settings) -> None:
    settings = settings_with_inbox(integration_settings)
    ids = await seed(db, settings)
    service = container.build_quote_service(db, settings)

    result = await service.create_quote(
        customer_id=ids["a"].id,
        option_id=ids["option"].id,
        quantity=5,
        idempotency_key="qtest-1",
        channel="app",
        reply_via="email",
    )
    quote = result.quote
    assert result.created and re.fullmatch(r"QR-\d{6,}", quote.reference)
    assert quote.is_backorder is False
    assert_no_stock_leak(QuoteCustomerOut.model_validate(quote).model_dump_json())

    history = (
        (
            await db.execute(
                select(QuoteStatusHistory).where(QuoteStatusHistory.quote_id == quote.id)
            )
        )
        .scalars()
        .all()
    )
    assert [(h.from_status, h.to_status) for h in history] == [(None, "requested")]
    checks = (
        (
            await db.execute(
                select(AvailabilityCheck).where(AvailabilityCheck.customer_id == ids["a"].id)
            )
        )
        .scalars()
        .all()
    )
    assert [(c.source, c.is_available) for c in checks] == [("quote", True)]
    outbox = (
        (await db.execute(select(OutboxMessage).where(OutboxMessage.quote_id == quote.id)))
        .scalars()
        .all()
    )
    # Only the business inbox is emailed (changed 2026-10-25).
    assert [(m.kind, m.status) for m in outbox] == [("quote_internal", "pending")]
    assert quote.reply_to == "qtest.a@example.com"
    for message in outbox:
        assert_no_stock_leak(message.payload)

    # A retry returns the same quote; a second quote gets a later reference.
    again = await service.create_quote(
        customer_id=ids["a"].id,
        option_id=ids["option"].id,
        quantity=5,
        idempotency_key="qtest-1",
        channel="app",
        reply_via="email",
    )
    assert (again.created, again.quote.id) == (False, quote.id)
    scarce = await container.build_catalog_admin_service(db).create_option(
        bearing_id=ids["option"].bearing_id,
        brand_id=ids["option"].brand_id,
        supplier_id=ids["supplier"].id,
        type="ZZ",
        qty=3,
    )
    # Not available: refused without consent, and the refused check is kept (counted).
    with pytest.raises(ConflictError) as exc:
        await service.create_quote(
            customer_id=ids["a"].id,
            option_id=scarce.option.id,
            quantity=4,
            idempotency_key="qtest-2",
            channel="app",
            reply_via="email",
        )
    assert exc.value.code == "order_consent_required"
    refused = (
        (
            await db.execute(
                select(AvailabilityCheck).where(
                    AvailabilityCheck.customer_id == ids["a"].id,
                    AvailabilityCheck.option_id == scarce.option.id,
                )
            )
        )
        .scalars()
        .all()
    )
    assert [(c.source, c.is_available) for c in refused] == [("quote", False)]
    second = await service.create_quote(
        customer_id=ids["a"].id,
        option_id=scarce.option.id,
        quantity=4,
        idempotency_key="qtest-2",
        channel="app",
        reply_via="email",
        order_consent=True,
    )
    assert second.quote.is_backorder is True
    assert int(second.quote.reference[3:]) > int(quote.reference[3:])


async def test_idempotency_unique_violation_is_reported_not_raised(
    db: AsyncSession, integration_settings: Settings
) -> None:
    """The race path: the database constraint, not the lookup, decides."""
    settings = settings_with_inbox(integration_settings)
    ids = await seed(db, settings)
    first = await container.build_quote_service(db, settings).create_quote(
        customer_id=ids["a"].id,
        option_id=ids["option"].id,
        quantity=1,
        idempotency_key="qtest-race",
        channel="app",
        reply_via="email",
    )
    repo = QuoteRepository(db)
    duplicate = type(first.quote)(
        **{
            c.key: getattr(first.quote, c.key)
            for c in first.quote.__table__.columns
            if c.key not in ("id", "reference")
        },
        id=uuid7(),
        reference=f"QR-T{uuid.uuid4().hex[:8]}",
    )
    history = QuoteStatusHistory(quote_id=duplicate.id, to_status="requested")
    assert await repo.add(duplicate, history) is False
    # The session is still usable after the savepoint rollback.
    assert await repo.get_by_idempotency_key(ids["a"].id, "qtest-race") is not None


async def test_customers_are_isolated(db: AsyncSession, integration_settings: Settings) -> None:
    settings = settings_with_inbox(integration_settings)
    ids = await seed(db, settings)
    service = container.build_quote_service(db, settings)
    quote = (
        await service.create_quote(
            customer_id=ids["a"].id,
            option_id=ids["option"].id,
            quantity=1,
            idempotency_key="qtest-iso",
            channel="app",
            reply_via="email",
        )
    ).quote
    with pytest.raises(NotFoundError):
        await service.get_for_customer(ids["b"].id, quote.id)
    items, total = await service.list_for_customer(ids["b"].id)
    assert (items, total) == ([], 0)


async def test_outbox_unique_per_quote_and_kind(
    db: AsyncSession, integration_settings: Settings
) -> None:
    settings = settings_with_inbox(integration_settings)
    ids = await seed(db, settings)
    quote = (
        await container.build_quote_service(db, settings).create_quote(
            customer_id=ids["a"].id,
            option_id=ids["option"].id,
            quantity=1,
            idempotency_key="qtest-uq",
            channel="app",
            reply_via="email",
        )
    ).quote
    with pytest.raises(IntegrityError):
        async with db.begin_nested():
            db.add(
                OutboxMessage(
                    id=uuid7(),
                    channel="email",
                    kind="quote_internal",
                    quote_id=quote.id,
                    payload={},
                )
            )
            await db.flush()


async def test_outbox_dispatch_retry_and_send(
    db: AsyncSession, integration_settings: Settings
) -> None:
    settings = settings_with_inbox(integration_settings)
    ids = await seed(db, settings)
    quote = (
        await container.build_quote_service(db, settings).create_quote(
            customer_id=ids["a"].id,
            option_id=ids["option"].id,
            quantity=1,
            idempotency_key="qtest-send",
            channel="app",
            reply_via="email",
        )
    ).quote
    # Other tests' rows are rolled back, but pending rows may exist on a shared branch: only
    # look at this quote's rows.
    sender = FakeEmailSender()
    sender.fail_with = EmailSendError("provider down")
    dispatcher = container.build_outbox_dispatcher(db, settings, sender)
    await dispatcher.dispatch_email_batch()

    rows = (
        (
            await db.execute(
                select(OutboxMessage)
                .where(OutboxMessage.quote_id == quote.id)
                .execution_options(populate_existing=True)
            )
        )
        .scalars()
        .all()
    )
    assert all(m.status == "pending" and m.attempts == 1 for m in rows)
    assert all(m.last_error == "provider down" and m.locked_until is None for m in rows)

    # Make them due again and recover.
    await db.execute(
        text("UPDATE outbox SET next_attempt_at = now() - interval '1 minute' WHERE quote_id = :q"),
        {"q": quote.id},
    )
    sender.fail_with = None
    await dispatcher.dispatch_email_batch()
    rows = (
        (
            await db.execute(
                select(OutboxMessage)
                .where(OutboxMessage.quote_id == quote.id)
                .execution_options(populate_existing=True)
            )
        )
        .scalars()
        .all()
    )
    assert all(m.status == "sent" and m.provider_message_id for m in rows)
    assert f"Quote request {quote.reference}: QT-6205-2RS x 1 (reply via Email)" in {
        m.subject for m in sender.sent
    }


async def test_status_change_locks_and_records(
    db: AsyncSession, integration_settings: Settings
) -> None:
    settings = settings_with_inbox(integration_settings)
    ids = await seed(db, settings)
    quote = (
        await container.build_quote_service(db, settings).create_quote(
            customer_id=ids["a"].id,
            option_id=ids["option"].id,
            quantity=1,
            idempotency_key="qtest-status",
            channel="app",
            reply_via="email",
        )
    ).quote
    admin = container.build_quote_admin_service(db)
    detail = await admin.change_status(quote.id, "quoted", admin_id=ids["admin"].id)
    assert [h.to_status for h in detail.history] == ["requested", "quoted"]
    assert detail.row.customer_company == "QTest A"
    with pytest.raises(ConflictError):
        await admin.change_status(quote.id, "requested", admin_id=ids["admin"].id)


async def test_quoted_option_blocks_hard_delete(
    db: AsyncSession, integration_settings: Settings
) -> None:
    """RESTRICT keeps quote history intact; import revert falls back to deactivating."""
    settings = settings_with_inbox(integration_settings)
    ids = await seed(db, settings)
    await container.build_quote_service(db, settings).create_quote(
        customer_id=ids["a"].id,
        option_id=ids["option"].id,
        quantity=1,
        idempotency_key="qtest-fk",
        channel="app",
        reply_via="email",
    )
    with pytest.raises(IntegrityError):
        async with db.begin_nested():
            await db.execute(
                text("DELETE FROM option_stock WHERE option_id = :o"), {"o": ids["option"].id}
            )
            await db.execute(
                text("DELETE FROM bearing_options WHERE id = :o"), {"o": ids["option"].id}
            )
