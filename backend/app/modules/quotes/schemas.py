"""Quote schemas per audience (ARCHITECTURE.md §4.3).

Customer schemas show the customer's own request only: the quantity they asked for, never
stock (BR-1); no supplier IDs, idempotency keys or internal notes.
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.notifications.models import OutboxMessage
from app.modules.quotes.admin_service import QuoteDetail
from app.modules.quotes.models import QuoteRequest
from app.modules.quotes.repository import QuoteAdminRow

type QuoteStatus = Literal["requested", "quoted", "closed", "cancelled"]
type ReplyVia = Literal["email", "whatsapp"]

# --- Customer audience -------------------------------------------------------------------


class QuoteCreateIn(BaseModel):
    option_id: uuid.UUID
    # strict: "50", 50.0 and true are rejected. The upper bound is the availability maximum.
    quantity: int = Field(strict=True, ge=1)
    # How the customer wants our reply: to their email, or on WhatsApp to their phone number.
    reply_via: ReplyVia
    # The customer agrees that we order the bearing if this quantity is not in stock. Without
    # it, a quantity that is not available is refused with 409 `order_consent_required`.
    order_consent: bool = Field(default=False, strict=True)
    note: str | None = Field(default=None, max_length=500)  # FR-Q-8 (app only)


class QuoteCustomerOut(BaseModel):
    """The values are the snapshot taken when the request was made (DATABASE.md §1)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reference: str
    status: QuoteStatus
    bearing_number: str = Field(validation_alias="snapshot_bearing_number")
    brand: str = Field(validation_alias="snapshot_brand")
    supplier: str = Field(validation_alias="snapshot_supplier")
    type: str | None = Field(validation_alias="snapshot_type")
    # The quantity the customer requested (their own input), not a stock level.
    quantity: int
    # Not available in that quantity: the customer asked us to order it (longer lead time).
    is_backorder: bool
    reply_via: ReplyVia
    reply_to: str  # the customer's own email or phone number we reply to
    note: str | None = Field(validation_alias="customer_note")
    channel: str
    created_at: datetime
    updated_at: datetime


class QuoteListCustomerOut(BaseModel):
    items: list[QuoteCustomerOut]
    total: int


# --- Admin audience ----------------------------------------------------------------------


class QuoteStatusIn(BaseModel):
    status: QuoteStatus
    note: str | None = Field(default=None, max_length=1000)


class QuoteAdminOut(BaseModel):
    id: uuid.UUID
    reference: str
    status: str
    customer_id: uuid.UUID
    customer_company: str | None
    customer_email: str
    option_id: uuid.UUID
    supplier_id: uuid.UUID
    bearing_number: str
    brand: str
    supplier: str
    type: str | None
    quantity: int
    is_backorder: bool  # an order request: not in stock, the customer asked us to order it
    reply_via: str
    reply_to: str
    customer_note: str | None
    channel: str
    created_at: datetime
    updated_at: datetime
    quoted_at: datetime | None
    closed_at: datetime | None

    @classmethod
    def from_row(cls, row: QuoteAdminRow) -> "QuoteAdminOut":
        q: QuoteRequest = row.quote
        return cls(
            id=q.id,
            reference=q.reference,
            status=q.status,
            customer_id=q.customer_id,
            customer_company=row.customer_company,
            customer_email=row.customer_email,
            option_id=q.option_id,
            supplier_id=q.supplier_id,
            bearing_number=q.snapshot_bearing_number,
            brand=q.snapshot_brand,
            supplier=q.snapshot_supplier,
            type=q.snapshot_type,
            quantity=q.quantity,
            is_backorder=q.is_backorder,
            reply_via=q.reply_via,
            reply_to=q.reply_to,
            customer_note=q.customer_note,
            channel=q.channel,
            created_at=q.created_at,
            updated_at=q.updated_at,
            quoted_at=q.quoted_at,
            closed_at=q.closed_at,
        )


class QuoteListAdminOut(BaseModel):
    items: list[QuoteAdminOut]
    total: int


class QuoteStatusHistoryAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    from_status: str | None
    to_status: str
    changed_by_admin_id: uuid.UUID | None  # None: created by the customer
    note: str | None
    created_at: datetime


class QuoteEmailAdminOut(BaseModel):
    """Delivery status of one quote email (FR-ADM-7 view)."""

    id: uuid.UUID
    kind: str
    status: str
    to: list[str]
    cc: list[str]
    subject: str
    attempts: int
    last_error: str | None
    next_attempt_at: datetime
    sent_at: datetime | None
    created_at: datetime

    @classmethod
    def from_model(cls, message: OutboxMessage) -> "QuoteEmailAdminOut":
        payload = message.payload
        return cls(
            id=message.id,
            kind=message.kind,
            status=message.status,
            to=list(payload.get("to", [])),
            cc=list(payload.get("cc", [])),
            subject=str(payload.get("subject", "")),
            attempts=message.attempts,
            last_error=message.last_error,
            next_attempt_at=message.next_attempt_at,
            sent_at=message.sent_at,
            created_at=message.created_at,
        )


class QuoteDetailAdminOut(BaseModel):
    quote: QuoteAdminOut
    history: list[QuoteStatusHistoryAdminOut]
    emails: list[QuoteEmailAdminOut]

    @classmethod
    def from_detail(cls, detail: QuoteDetail) -> "QuoteDetailAdminOut":
        return cls(
            quote=QuoteAdminOut.from_row(detail.row),
            history=[QuoteStatusHistoryAdminOut.model_validate(h) for h in detail.history],
            emails=[QuoteEmailAdminOut.from_model(e) for e in detail.emails],
        )
