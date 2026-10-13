from datetime import UTC, datetime

from app.modules.notifications.emails import (
    QuoteEmailContext,
    quote_internal_email,
    quote_supplier_email,
)
from tests.br1 import assert_no_stock_leak


def context(**overrides: object) -> QuoteEmailContext:
    values: dict[str, object] = {
        "reference": "QR-000042",
        "created_at": datetime(2026, 10, 1, 9, 30, tzinfo=UTC),
        "channel": "app",
        "quantity": 50,
        "bearing_number": "6205-2RS",
        "brand": "SKF",
        "type": "2RS",
        "supplier": "Karachi Bearing House",
        "customer_company": "Acme Traders",
        "customer_contact": "Ali",
        "is_backorder": False,
        "customer_note": None,
    }
    values.update(overrides)
    return QuoteEmailContext(**values)  # type: ignore[arg-type]


def test_contents_and_business_time_zone() -> None:
    """FR-MAIL-1 fields; times in the business time zone (UTC+5 for Asia/Karachi)."""
    email = quote_supplier_email(
        context(), to=["s@x.example"], cc=["c@x.example"], timezone="Asia/Karachi"
    )
    assert email["to"] == ["s@x.example"] and email["cc"] == ["c@x.example"]
    assert email["subject"] == "Request for quotation QR-000042: 6205-2RS x 50"
    for expected in (
        "QR-000042",
        "Acme Traders (Ali)",
        "6205-2RS",
        "SKF",
        "2RS",
        "50",
        "Mobile app",
    ):
        assert expected in email["body_text"]
    assert "2026-10-01 14:30 PKT" in email["body_text"]
    assert_no_stock_leak(email)


def test_html_is_escaped_and_subject_is_one_line() -> None:
    ctx = context(
        customer_company="<script>alert(1)</script>",
        bearing_number="6205\r\nBcc: victim@example.com",
        customer_note="a\nb",
    )
    email = quote_internal_email(ctx, to=["in@x.example"], timezone="UTC")
    assert "<script>" not in email["body_html"]
    assert "&lt;script&gt;" in email["body_html"]
    assert "\n" not in email["subject"] and "\r" not in email["subject"]
    assert "Customer note" in email["body_text"]


def test_supplier_email_has_no_internal_details() -> None:
    """FR-MAIL-2: no backorder flag, no customer note, no other data."""
    ctx = context(is_backorder=True, customer_note="Our margin is thin")
    supplier = quote_supplier_email(ctx, to=["s@x.example"], cc=[], timezone="UTC")
    internal = quote_internal_email(ctx, to=["in@x.example"], timezone="UTC")
    assert "backorder" in internal["body_text"] and "Our margin" in internal["body_text"]
    assert "backorder" not in supplier["body_text"] and "Our margin" not in supplier["body_text"]
