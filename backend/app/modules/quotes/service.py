"""Quote requests for customers (FR-Q-1..5, FR-Q-7, BR-3, BR-5). Channel-agnostic: the app
router now and the WhatsApp bot in B5 call the same create_quote().

create_quote() does everything in ONE transaction (DATABASE.md §6): server-side availability
re-check (counted against the anti-probing budget), the quote with its catalog snapshot, the
first status-history row, and the notification email to the business inbox in the outbox.
Emails are sent later by the worker, so a provider outage never loses or delays a quote
(NFR-B6).

The flow (changed 2026-10-25):
- In stock: a quote request. The customer chose how we reply (email or WhatsApp).
- Not in stock: refused with 409 `order_consent_required` unless the customer agreed that we
  order it for them (order_consent); then it is an order request (is_backorder = true).
- Only the business inbox is emailed; suppliers are no longer emailed.
"""

import re
import uuid
from dataclasses import dataclass
from typing import Literal

from uuid_utils.compat import uuid7

from app.core.clock import Clock, utcnow
from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.core.logging import get_logger
from app.core.uow import UnitOfWork
from app.modules.availability.service import AvailabilityService, Channel
from app.modules.catalog.repository import OrderableOption
from app.modules.customers.models import Customer
from app.modules.customers.repository import CustomerRepository
from app.modules.notifications.emails import QuoteEmailContext, quote_internal_email
from app.modules.notifications.models import KIND_QUOTE_INTERNAL, OutboxMessage
from app.modules.notifications.repository import OutboxRepository
from app.modules.quotes.models import (
    QUOTE_STATUSES,
    REPLY_CHANNELS,
    QuoteRequest,
    QuoteStatusHistory,
)
from app.modules.quotes.repository import QuoteRepository
from app.modules.quotes.status import format_reference

log = get_logger(__name__)

MAX_PAGE_SIZE = 50
MAX_NOTE_LENGTH = 500
# Client-chosen key (a UUID is ideal): printable ASCII, no spaces.
_IDEMPOTENCY_KEY = re.compile(r"^[\x21-\x7e]{1,100}$")

type ReplyVia = Literal["email", "whatsapp"]

NO_INBOX = "No business inbox is configured (BUSINESS_INBOX_EMAIL)."
ORDER_CONSENT_REQUIRED = (
    "This quantity is not available right now, but we can order it for you. "
    "Send the request again with order_consent set to true if you want us to order it."
)
PHONE_REQUIRED = (
    "We have no phone number for your account, so we cannot reply on WhatsApp. "
    "Choose email, or ask us to add your phone number."
)


@dataclass(frozen=True)
class QuoteNotificationConfig:
    business_inbox: list[str]
    timezone: str


@dataclass(frozen=True)
class CreatedQuote:
    quote: QuoteRequest
    created: bool  # False: the idempotency key was used before; this is the original quote


class QuoteService:
    def __init__(
        self,
        *,
        uow: UnitOfWork,
        quotes: QuoteRepository,
        availability: AvailabilityService,
        customers: CustomerRepository,
        outbox: OutboxRepository,
        notifications: QuoteNotificationConfig,
        clock: Clock = utcnow,
    ) -> None:
        self.uow = uow
        self.quotes = quotes
        self.availability = availability
        self.customers = customers
        self.outbox = outbox
        self.notifications = notifications
        self.clock = clock

    async def create_quote(
        self,
        *,
        customer_id: uuid.UUID,
        option_id: uuid.UUID,
        quantity: int,
        idempotency_key: str,
        channel: Channel,
        reply_via: ReplyVia,
        order_consent: bool = False,
        note: str | None = None,
    ) -> CreatedQuote:
        """Creates the quote, or returns the existing one if this key was used before.

        Not available: 409 `order_consent_required` unless order_consent is true; then the
        quote is an order request (is_backorder = true). order_consent is ignored when the
        quantity is available. Reusing a key for a different request is a 409.
        """
        key = _check_idempotency_key(idempotency_key)
        quantity = self.availability.validate_quantity(quantity)
        if reply_via not in REPLY_CHANNELS:
            raise InvalidInputError(
                "reply_via must be email or whatsapp.", code="invalid_reply_via"
            )
        note = _clean_note(note)

        # Look the key up first: a retry must not use up the check budget or record a check.
        existing = await self.quotes.get_by_idempotency_key(customer_id, key)
        if existing is not None:
            return CreatedQuote(
                _same_request(existing, option_id, quantity, reply_via), created=False
            )

        option = await self.availability.get_orderable_option(option_id)
        customer = await self.customers.get(customer_id)
        if customer is None:
            raise NotFoundError("Customer not found.")
        reply_to = customer.phone_e164 if reply_via == "whatsapp" else customer.email
        if not reply_to:
            raise InvalidInputError(PHONE_REQUIRED, code="phone_required")

        available = await self.availability.evaluate(
            customer_id=customer_id,
            option_id=option.option_id,
            quantity=quantity,
            channel=channel,
            source="quote",
        )
        if not available and not order_consent:
            # Keep the counted, recorded check: rolling it back would let anyone probe stock
            # through this endpoint without using up the budget (BR-1, FR-AV-4).
            await self.uow.commit()
            raise ConflictError(ORDER_CONSENT_REQUIRED, code="order_consent_required")

        now = self.clock()
        quote = QuoteRequest(
            id=uuid7(),
            reference=format_reference(await self.quotes.next_reference_number()),
            customer_id=customer_id,
            option_id=option.option_id,
            supplier_id=option.supplier_id,
            quantity=quantity,
            channel=channel,
            status="requested",
            is_backorder=not available,
            reply_via=reply_via,
            reply_to=reply_to,
            customer_note=note,
            idempotency_key=key,
            snapshot_bearing_number=option.bearing_number,
            snapshot_brand=option.brand_name,
            snapshot_supplier=option.supplier_name,
            snapshot_type=option.type,
            created_at=now,
            updated_at=now,
        )
        history = QuoteStatusHistory(
            quote_id=quote.id, from_status=None, to_status="requested", created_at=now
        )
        if not await self.quotes.add(quote, history):
            # A concurrent request with the same key won: undo ours and return theirs.
            await self.uow.rollback()
            winner = await self.quotes.get_by_idempotency_key(customer_id, key)
            if winner is None:  # pragma: no cover - the unique violation proves it exists
                raise ConflictError("Please retry the request.", code="idempotency_conflict")
            return CreatedQuote(
                _same_request(winner, option_id, quantity, reply_via), created=False
            )

        await self.outbox.add_all(await self._emails(quote, option, customer))
        await self.uow.commit()
        log.info(
            "quote.created",
            quote_id=str(quote.id),
            reference=quote.reference,
            channel=channel,
            backorder=quote.is_backorder,
            reply_via=reply_via,
        )
        return CreatedQuote(quote, created=True)

    async def list_for_customer(
        self,
        customer_id: uuid.UUID,
        *,
        status: str | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[QuoteRequest], int]:
        if status is not None and status not in QUOTE_STATUSES:
            raise InvalidInputError("Unknown status.", code="invalid_status")
        return await self.quotes.list_for_customer(
            customer_id,
            status=status,
            offset=max(offset, 0),
            limit=min(max(limit, 1), MAX_PAGE_SIZE),
        )

    async def get_for_customer(self, customer_id: uuid.UUID, quote_id: uuid.UUID) -> QuoteRequest:
        """Another customer's quote is a plain 404, indistinguishable from a missing one."""
        quote = await self.quotes.get_for_customer(customer_id, quote_id)
        if quote is None:
            raise NotFoundError("Quote request not found.", code="quote_not_found")
        return quote

    async def _emails(
        self, quote: QuoteRequest, option: OrderableOption, customer: Customer
    ) -> list[OutboxMessage]:
        """The email to the business inbox (BR-3). Without an inbox the row is stored as failed
        with the reason, so admins see it, rather than blocking the quote."""
        ctx = QuoteEmailContext(
            reference=quote.reference,
            created_at=quote.created_at,
            channel=quote.channel,
            quantity=quote.quantity,
            bearing_number=option.bearing_number,
            brand=option.brand_name,
            type=option.type,
            supplier=option.supplier_name,
            city=option.city,
            customer_company=customer.company_name,
            customer_email=customer.email,
            customer_contact=customer.contact_name,
            customer_phone=customer.phone_e164,
            is_backorder=quote.is_backorder,
            customer_note=quote.customer_note,
            reply_via=quote.reply_via,
            reply_to=quote.reply_to,
        )
        inbox = self.notifications.business_inbox
        internal = quote_internal_email(ctx, to=inbox, timezone=self.notifications.timezone)
        return [self._outbox_row(quote, KIND_QUOTE_INTERNAL, internal, None if inbox else NO_INBOX)]

    def _outbox_row(
        self, quote: QuoteRequest, kind: str, payload: dict[str, object], error: str | None
    ) -> OutboxMessage:
        if error is not None:
            log.error("quote.email_not_addressed", quote_id=str(quote.id), kind=kind)
        return OutboxMessage(
            id=uuid7(),
            channel="email",
            kind=kind,
            quote_id=quote.id,
            payload=payload,
            status="failed" if error else "pending",
            attempts=0,
            next_attempt_at=quote.created_at,
            last_error=error,
            created_at=quote.created_at,
        )


def _check_idempotency_key(value: str) -> str:
    if not _IDEMPOTENCY_KEY.fullmatch(value or ""):
        raise InvalidInputError(
            "Idempotency-Key must be 1 to 100 printable characters without spaces.",
            code="invalid_idempotency_key",
        )
    return value


def _clean_note(note: str | None) -> str | None:
    text = " ".join((note or "").split())
    if len(text) > MAX_NOTE_LENGTH:
        raise InvalidInputError(
            f"The note is longer than {MAX_NOTE_LENGTH} characters.", code="invalid_note"
        )
    return text or None


def _same_request(
    quote: QuoteRequest, option_id: uuid.UUID, quantity: int, reply_via: str
) -> QuoteRequest:
    if quote.option_id != option_id or quote.quantity != quantity or quote.reply_via != reply_via:
        raise ConflictError(
            "This Idempotency-Key was already used for a different request.",
            code="idempotency_key_reused",
        )
    return quote
