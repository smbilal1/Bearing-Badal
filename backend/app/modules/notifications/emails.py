"""Quote notification emails (FR-MAIL-1, FR-MAIL-2), rendered when the quote is created and
stored in the outbox payload.

Pure functions over the quote's own values: no stock (this module may not import it, BR-1) and
nothing about other customers. Values are HTML-escaped, and the subject is kept on one line so
customer-entered text cannot inject headers.
"""

from dataclasses import dataclass
from datetime import datetime
from html import escape
from typing import Any
from zoneinfo import ZoneInfo

CHANNEL_LABELS = {"app": "Mobile app", "whatsapp": "WhatsApp"}


@dataclass(frozen=True)
class QuoteEmailContext:
    reference: str
    created_at: datetime
    channel: str
    quantity: int
    bearing_number: str
    brand: str
    type: str | None
    supplier: str
    customer_company: str
    customer_contact: str | None
    is_backorder: bool
    customer_note: str | None


def _one_line(value: str) -> str:
    return " ".join(value.split())


def _local_time(value: datetime, timezone: str) -> str:
    return value.astimezone(ZoneInfo(timezone)).strftime("%Y-%m-%d %H:%M %Z")


def _customer(ctx: QuoteEmailContext) -> str:
    if ctx.customer_contact:
        return f"{ctx.customer_company} ({ctx.customer_contact})"
    return ctx.customer_company


def _bodies(intro: str, rows: list[tuple[str, str]], outro: str | None) -> tuple[str, str]:
    width = max(len(label) for label, _ in rows)
    text_lines = [intro, ""] + [f"{label.ljust(width)}  {value}" for label, value in rows]
    html_rows = "".join(
        f"<tr><th align='left' style='padding:2px 12px 2px 0'>{escape(label)}</th>"
        f"<td>{escape(value)}</td></tr>"
        for label, value in rows
    )
    html = f"<p>{escape(intro)}</p><table>{html_rows}</table>"
    if outro:
        text_lines += ["", outro]
        html += f"<p>{escape(outro)}</p>"
    return "\n".join(text_lines) + "\n", html


def _payload(
    *, to: list[str], cc: list[str], subject: str, body_text: str, body_html: str
) -> dict[str, Any]:
    return {
        "to": to,
        "cc": cc,
        "subject": _one_line(subject),
        "body_text": body_text,
        "body_html": body_html,
    }


def _item_rows(ctx: QuoteEmailContext, timezone: str) -> list[tuple[str, str]]:
    return [
        ("Reference", ctx.reference),
        ("Customer", _customer(ctx)),
        ("Bearing number", ctx.bearing_number),
        ("Brand", ctx.brand),
        ("Type", ctx.type or "-"),
        ("Quantity", str(ctx.quantity)),
        ("Channel", CHANNEL_LABELS.get(ctx.channel, ctx.channel)),
        ("Requested at", _local_time(ctx.created_at, timezone)),
    ]


def quote_internal_email(ctx: QuoteEmailContext, *, to: list[str], timezone: str) -> dict[str, Any]:
    """To the business inbox. May mention the backorder flag: it is ours, not a stock number."""
    rows = [*_item_rows(ctx, timezone), ("Supplier", ctx.supplier)]
    if ctx.is_backorder:
        rows.append(("Availability", "Not available from stock at request time (backorder)"))
    if ctx.customer_note:
        rows.append(("Customer note", _one_line(ctx.customer_note)))
    body_text, body_html = _bodies("A new quote request was received.", rows, None)
    return _payload(
        to=to,
        cc=[],
        subject=f"Quote request {ctx.reference}: {ctx.bearing_number} x {ctx.quantity}",
        body_text=body_text,
        body_html=body_html,
    )


def quote_supplier_email(
    ctx: QuoteEmailContext, *, to: list[str], cc: list[str], timezone: str
) -> dict[str, Any]:
    """To the option's supplier (FR-MAIL-2): this request only, no stock, no internal notes."""
    body_text, body_html = _bodies(
        "Please quote for the following request.",
        _item_rows(ctx, timezone),
        f"Please reply quoting reference {ctx.reference}.",
    )
    return _payload(
        to=to,
        cc=cc,
        subject=f"Request for quotation {ctx.reference}: {ctx.bearing_number} x {ctx.quantity}",
        body_text=body_text,
        body_html=body_html,
    )
