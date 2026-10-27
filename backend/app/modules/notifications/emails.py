"""Quote notification email (FR-MAIL-1), rendered when the quote is created and stored in the
outbox payload. Only the business inbox is emailed (changed 2026-10-25: no supplier email).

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
REPLY_LABELS = {"email": "Email", "whatsapp": "WhatsApp"}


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
    customer_company: str | None  # optional for signed-up customers
    customer_email: str
    customer_contact: str | None
    is_backorder: bool  # not available; the customer asked us to order it
    customer_note: str | None
    reply_via: str  # "email" or "whatsapp"
    reply_to: str  # the email address or phone number to reply to
    customer_phone: str | None = None
    city: str | None = None


def _one_line(value: str) -> str:
    return " ".join(value.split())


def _local_time(value: datetime, timezone: str) -> str:
    return value.astimezone(ZoneInfo(timezone)).strftime("%Y-%m-%d %H:%M %Z")


def _customer(ctx: QuoteEmailContext) -> str:
    name = ctx.customer_company or ctx.customer_email
    if ctx.customer_contact:
        return f"{name} ({ctx.customer_contact})"
    return name


def _request_type(ctx: QuoteEmailContext) -> str:
    return "Order request" if ctx.is_backorder else "Quote request"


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


def quote_internal_email(ctx: QuoteEmailContext, *, to: list[str], timezone: str) -> dict[str, Any]:
    """To the business inbox: the request, and how and where the customer wants our reply.

    The availability line is ours to see (yes/no at request time), never a stock number."""
    reply = f"{REPLY_LABELS.get(ctx.reply_via, ctx.reply_via)}: {ctx.reply_to}"
    rows = [
        ("Reference", ctx.reference),
        ("Request type", _request_type(ctx)),
        ("Customer", _customer(ctx)),
        ("Customer email", ctx.customer_email),
        ("Customer phone", ctx.customer_phone or "-"),
        ("Reply via", reply),
        ("Bearing number", ctx.bearing_number),
        ("Brand", ctx.brand),
        ("Type", ctx.type or "-"),
        ("Quantity", str(ctx.quantity)),
        ("City", ctx.city or "-"),
        ("Supplier", ctx.supplier),
        ("Availability", "Not in stock" if ctx.is_backorder else "In stock"),
        ("Requested from", CHANNEL_LABELS.get(ctx.channel, ctx.channel)),
        ("Requested at", _local_time(ctx.created_at, timezone)),
    ]
    if ctx.customer_note:
        rows.append(("Customer note", _one_line(ctx.customer_note)))
    if ctx.is_backorder:
        intro = (
            "A customer asked us to order a bearing that is not in stock in this quantity. "
            "The customer agreed that we order it for them."
        )
    else:
        intro = "A customer requested a quotation for a bearing that is in stock."
    body_text, body_html = _bodies(intro, rows, f"Please reply to the customer by {reply}.")
    return _payload(
        to=to,
        cc=[],
        subject=(
            f"{_request_type(ctx)} {ctx.reference}: {ctx.bearing_number} x {ctx.quantity}"
            f" (reply via {REPLY_LABELS.get(ctx.reply_via, ctx.reply_via)})"
        ),
        body_text=body_text,
        body_html=body_html,
    )


def signup_code_email(*, to: str, code: str, valid_minutes: int) -> dict[str, Any]:
    """The sign-up verification code. The code is in the subject so it shows in the inbox
    preview (and in the fake sender's log during development)."""
    body_text, body_html = _bodies(
        "Use this code to verify your email address and finish creating your account.",
        [("Verification code", code), ("Valid for", f"{valid_minutes} minutes")],
        "If you did not try to create an account, you can ignore this email.",
    )
    return _payload(
        to=[to],
        cc=[],
        subject=f"Your verification code: {code}",
        body_text=body_text,
        body_html=body_html,
    )
