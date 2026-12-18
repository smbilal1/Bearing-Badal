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
    supplier: str | None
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


# Email HTML: table layout with inline styles, which is what Gmail/Outlook render reliably.
# Colours follow the customer app (Bearing-Badal-App/src/theme/tokens.ts).
BRAND_NAME = "Bearing Badal"
_PAGE_BG = "#F5F4F1"
_CARD_BG = "#FFFFFF"
_INK = "#25282F"
_MUTED = "#757982"
_BORDER = "#E5E5E3"
_PRIMARY = "#2557D6"
_PRIMARY_SOFT = "#EEF2FC"
_FONT = "-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,Helvetica,Arial,sans-serif"


def _detail_rows_html(rows: list[tuple[str, str]]) -> str:
    cells = []
    for index, (label, value) in enumerate(rows):
        border = "" if index == len(rows) - 1 else f"border-bottom:1px solid {_BORDER};"
        cells.append(
            f"<tr>"
            f"<td style='padding:10px 16px 10px 0;{border}color:{_MUTED};font-size:14px;"
            f"white-space:nowrap;vertical-align:top'>{escape(label)}</td>"
            f"<td style='padding:10px 0;{border}color:{_INK};font-size:14px;"
            f"font-weight:600;word-break:break-word'>{escape(value)}</td>"
            f"</tr>"
        )
    return (
        "<table role='presentation' width='100%' cellpadding='0' cellspacing='0' "
        f"style='border-collapse:collapse;margin:8px 0 0'>{''.join(cells)}</table>"
    )


def _layout(
    *,
    title: str,
    preheader: str,
    intro: str,
    rows: list[tuple[str, str]],
    outro: str | None,
    badge: str | None = None,
    code: str | None = None,
    code_note: str | None = None,
    action: tuple[str, str] | None = None,
) -> str:
    """The full HTML document: brand header, white card, optional badge, large code box or
    action button (label, https URL), the detail rows, and a footer. Every value is escaped
    here."""
    badge_html = (
        f"<div style='display:inline-block;background:{_PRIMARY_SOFT};color:{_PRIMARY};"
        f"font-size:12px;font-weight:700;letter-spacing:.4px;text-transform:uppercase;"
        f"padding:4px 10px;border-radius:999px;margin:0 0 12px'>{escape(badge)}</div>"
        if badge
        else ""
    )
    code_html = ""
    if code:
        note = (
            f"<div style='color:{_MUTED};font-size:13px;margin-top:8px'>{escape(code_note)}</div>"
            if code_note
            else ""
        )
        code_html = (
            f"<div style='background:{_PRIMARY_SOFT};border-radius:12px;padding:20px;"
            f"text-align:center;margin:20px 0 8px'>"
            f"<div style='font-family:Consolas,Menlo,monospace;font-size:34px;font-weight:700;"
            f"letter-spacing:10px;color:{_PRIMARY};padding-left:10px'>{escape(code)}</div>"
            f"{note}</div>"
        )
    action_html = ""
    if action:
        label, url = action
        href = escape(url, quote=True)
        action_html = (
            f"<table role='presentation' cellpadding='0' cellspacing='0' style='margin:24px 0 8px'>"
            f"<tr><td style='background:{_PRIMARY};border-radius:10px'>"
            f"<a href='{href}' style='display:inline-block;padding:13px 26px;color:#ffffff;"
            f"font-size:15px;font-weight:700;text-decoration:none'>{escape(label)}</a>"
            f"</td></tr></table>"
            f"<div style='color:{_MUTED};font-size:12px;line-height:1.5;word-break:break-all'>"
            f"Button not working? Copy this link into your browser:<br>"
            f"<a href='{href}' style='color:{_PRIMARY}'>{escape(url)}</a></div>"
        )
    rows_html = _detail_rows_html(rows) if rows else ""
    outro_html = (
        f"<p style='margin:24px 0 0;color:{_MUTED};font-size:13px;line-height:1.5'>"
        f"{escape(outro)}</p>"
        if outro
        else ""
    )
    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>{escape(title)}</title></head>"
        f"<body style='margin:0;padding:0;background:{_PAGE_BG};font-family:{_FONT}'>"
        # Preheader: the grey preview line next to the subject in the inbox list.
        f"<div style='display:none;max-height:0;overflow:hidden;opacity:0'>"
        f"{escape(preheader)}</div>"
        f"<table role='presentation' width='100%' cellpadding='0' cellspacing='0' "
        f"style='background:{_PAGE_BG};font-family:{_FONT}'><tr><td align='center' "
        f"style='padding:32px 16px'>"
        f"<table role='presentation' width='100%' cellpadding='0' cellspacing='0' "
        f"style='max-width:560px'>"
        f"<tr><td style='padding:0 4px 16px;font-size:20px;font-weight:700;color:{_PRIMARY}'>"
        f"{BRAND_NAME}</td></tr>"
        f"<tr><td style='background:{_CARD_BG};border:1px solid {_BORDER};border-radius:16px;"
        f"padding:32px 28px;font-family:{_FONT}'>"
        f"{badge_html}"
        f"<h1 style='margin:0 0 12px;font-size:22px;line-height:1.3;color:{_INK}'>"
        f"{escape(title)}</h1>"
        f"<p style='margin:0;color:{_INK};font-size:15px;line-height:1.6'>{escape(intro)}</p>"
        f"{code_html}{action_html}{rows_html}{outro_html}"
        f"</td></tr>"
        f"<tr><td style='padding:16px 4px 0;color:{_MUTED};font-size:12px;line-height:1.5;"
        f"text-align:center'>{BRAND_NAME} · This is an automated message, please do not reply "
        f"to it.</td></tr>"
        f"</table></td></tr></table></body></html>"
    )


def _text_body(intro: str, rows: list[tuple[str, str]], outro: str | None) -> str:
    lines = [intro]
    if rows:
        width = max(len(label) for label, _ in rows)
        lines += [""] + [f"{label.ljust(width)}  {value}" for label, value in rows]
    if outro:
        lines += ["", outro]
    lines += ["", f"-- {BRAND_NAME}"]
    return "\n".join(lines) + "\n"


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
        ("Supplier", ctx.supplier or "-"),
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
    outro = f"Please reply to the customer by {reply}."
    title = f"{_request_type(ctx)} {ctx.reference}"
    body_text = _text_body(intro, rows, outro)
    body_html = _layout(
        title=title,
        preheader=f"{ctx.bearing_number} x {ctx.quantity}, {_customer(ctx)}",
        intro=intro,
        rows=rows,
        outro=outro,
        badge=_request_type(ctx),
    )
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
    intro = (
        "Enter this code in the app to verify your email address and finish creating your account."
    )
    outro = (
        "If you did not try to create an account, you can ignore this email. "
        "Never share this code with anyone."
    )
    body_text = _text_body(
        intro,
        [("Verification code", code), ("Valid for", f"{valid_minutes} minutes")],
        outro,
    )
    body_html = _layout(
        title="Verify your email",
        preheader=f"Your code is {code}. It is valid for {valid_minutes} minutes.",
        intro=intro,
        rows=[],
        outro=outro,
        code=code,
        code_note=f"Valid for {valid_minutes} minutes",
    )
    return _payload(
        to=[to],
        cc=[],
        subject=f"Your verification code: {code}",
        body_text=body_text,
        body_html=body_html,
    )


def admin_password_reset_email(
    *, to: str, name: str, link: str, valid_minutes: int
) -> dict[str, Any]:
    """The admin "forgot password" link. The link opens the portal's reset page; it works once
    and expires after valid_minutes."""
    intro = (
        f"Hello {_one_line(name)}, we received a request to reset the password for your "
        f"{BRAND_NAME} admin account. Click the button below to choose a new password."
    )
    outro = (
        f"This link works once and expires in {valid_minutes} minutes. If you did not ask to "
        "reset your password, you can ignore this email: your password stays the same."
    )
    body_text = _text_body(
        intro, [("Reset link", link), ("Valid for", f"{valid_minutes} minutes")], outro
    )
    body_html = _layout(
        title="Reset your password",
        preheader=f"Choose a new password for your admin account. The link is valid for "
        f"{valid_minutes} minutes.",
        intro=intro,
        rows=[],
        outro=outro,
        action=("Reset password", link),
    )
    return _payload(
        to=[to],
        cc=[],
        subject=f"Reset your {BRAND_NAME} admin password",
        body_text=body_text,
        body_html=body_html,
    )
