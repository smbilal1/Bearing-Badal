from datetime import UTC, datetime

from app.modules.notifications.emails import QuoteEmailContext, quote_internal_email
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
        "customer_email": "buyer@acme.example",
        "customer_contact": "Ali",
        "is_backorder": False,
        "customer_note": None,
        "reply_via": "email",
        "reply_to": "buyer@acme.example",
        "customer_phone": "+923001234567",
        "city": "Lahore",
    }
    values.update(overrides)
    return QuoteEmailContext(**values)  # type: ignore[arg-type]


def test_contents_and_business_time_zone() -> None:
    """FR-MAIL-1 fields; times in the business time zone (UTC+5 for Asia/Karachi)."""
    email = quote_internal_email(context(), to=["in@x.example"], timezone="Asia/Karachi")
    assert email["to"] == ["in@x.example"] and email["cc"] == []
    assert email["subject"] == "Quote request QR-000042: 6205-2RS x 50 (reply via Email)"
    for expected in (
        "QR-000042",
        "Quote request",
        "Acme Traders (Ali)",
        "buyer@acme.example",
        "+923001234567",
        "Email: buyer@acme.example",
        "6205-2RS",
        "SKF",
        "2RS",
        "50",
        "Karachi Bearing House",
        "Lahore",
        "In stock",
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


def test_order_request_states_the_customers_consent() -> None:
    ctx = context(is_backorder=True, reply_via="whatsapp", reply_to="+923001234567")
    email = quote_internal_email(ctx, to=["in@x.example"], timezone="UTC")
    assert email["subject"] == "Order request QR-000042: 6205-2RS x 50 (reply via WhatsApp)"
    body = email["body_text"]
    assert "agreed that we order it" in body
    assert "Not in stock" in body
    assert "WhatsApp: +923001234567" in body
    assert_no_stock_leak(email)


def test_signed_up_customer_without_company_is_shown_by_email() -> None:
    email = quote_internal_email(
        context(customer_company=None, customer_contact=None), to=["in@x.example"], timezone="UTC"
    )
    assert "buyer@acme.example" in email["body_text"]
