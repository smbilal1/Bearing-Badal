"""Quote requests for customers (FR-Q-1..5, FR-Q-7, BR-3, BR-5). Channel-agnostic: the app
router now and the WhatsApp bot in B5 call the same create_quote().

create_quote() does everything in ONE transaction (DATABASE.md §6): server-side availability
re-check (counted against the anti-probing budget), the quote with its catalog snapshot, the
first status-history row, and both notification emails in the outbox. Emails are sent later by
the worker, so a provider outage never loses or delays a quote (NFR-B6).
"""

import re
import uuid
from dataclasses import dataclass

from uuid_utils.compat import uuid7

from app.core.clock import Clock, utcnow
from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.core.logging import get_logger
from app.core.uow import UnitOfWork
from app.modules.availability.service import AvailabilityService, Channel
from app.modules.catalog.repository import OrderableOption
from app.modules.customers.models import Customer
from app.modules.customers.repository import CustomerRepository
from app.modules.notifications.emails import (
    QuoteEmailContext,
    quote_internal_email,
    quote_supplier_email,
)
from app.modules.notifications.models import (
    KIND_QUOTE_INTERNAL,
    KIND_QUOTE_SUPPLIER,
    OutboxMessage,
)
from app.modules.notifications.repository import OutboxRepository
from app.modules.quotes.models import QUOTE_STATUSES, QuoteRequest, QuoteStatusHistory
from app.modules.quotes.repository import QuoteRepository
from app.modules.quotes.status import format_reference
from app.modules.suppliers.repository import SupplierEmailRepository

log = get_logger(__name__)

MAX_PAGE_SIZE = 50
MAX_NOTE_LENGTH = 500
# Client-chosen key (a UUID is ideal): printable ASCII, no spaces.
_IDEMPOTENCY_KEY = re.compile(r"^[\x21-\x7e]{1,100}$")

NO_INBOX = "No business inbox is configured (BUSINESS_INBOX_EMAIL)."
NO_SUPPLIER_EMAIL = "The supplier has no active email address. Add one, then resend."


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
        supplier_emails: SupplierEmailRepository,
        outbox: OutboxRepository,
        notifications: QuoteNotificationConfig,
        clock: Clock = utcnow,
    ) -> None:
        self.uow = uow
        self.quotes = quotes
        self.availability = availability
        self.customers = customers
        self.supplier_emails = supplier_emails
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
        note: str | None = None,
    ) -> CreatedQuote:
        """Creates the quote, or returns the existing one if this key was used before.

        Not available is not an error (Q2): the quote is created with is_backorder = true.
        Reusing a key for a different option or quantity is a 409.
        """
        key = _check_idempotency_key(idempotency_key)
        quantity = self.availability.validate_quantity(quantity)
        note = _clean_note(note)

        # Look the key up first: a retry must not use up the check budget or record a check.
        existing = await self.quotes.get_by_idempotency_key(customer_id, key)
        if existing is not None:
            return CreatedQuote(_same_request(existing, option_id, quantity), created=False)

        option = await self.availability.get_orderable_option(option_id)
        customer = await self.customers.get(customer_id)
        if customer is None:
            raise NotFoundError("Customer not found.")
        available = await self.availability.evaluate(
            customer_id=customer_id,
            option_id=option.option_id,
            quantity=quantity,
            channel=channel,
            source="quote",
        )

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
            return CreatedQuote(_same_request(winner, option_id, quantity), created=False)

        await self.outbox.add_all(await self._emails(quote, option, customer))
        await self.uow.commit()
        log.info(
            "quote.created",
            quote_id=str(quote.id),
            reference=quote.reference,
            channel=channel,
            backorder=quote.is_backorder,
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
        """The internal and the supplier email (BR-3). A row without recipients is stored as
        failed with the reason, so admins see it, rather than blocking the quote."""
        ctx = QuoteEmailContext(
            reference=quote.reference,
            created_at=quote.created_at,
            channel=quote.channel,
            quantity=quote.quantity,
            bearing_number=option.bearing_number,
            brand=option.brand_name,
            type=option.type,
            supplier=option.supplier_name,
            customer_company=customer.company_name,
            customer_contact=customer.contact_name,
            is_backorder=quote.is_backorder,
            customer_note=quote.customer_note,
        )
        timezone = self.notifications.timezone
        inbox = self.notifications.business_inbox
        internal = quote_internal_email(ctx, to=inbox, timezone=timezone)

        emails = await self.supplier_emails.list_for_supplier(quote.supplier_id)
        active = [e for e in emails if e.is_active]
        to = [e.email for e in active if e.kind == "to"]
        cc = [e.email for e in active if e.kind == "cc"]
        if not to:  # only Cc addresses: send to them directly
            to, cc = cc, []
        supplier = quote_supplier_email(ctx, to=to, cc=cc, timezone=timezone)

        return [
            self._outbox_row(quote, KIND_QUOTE_INTERNAL, internal, None if inbox else NO_INBOX),
            self._outbox_row(
                quote, KIND_QUOTE_SUPPLIER, supplier, None if to else NO_SUPPLIER_EMAIL
            ),
        ]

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


def _same_request(quote: QuoteRequest, option_id: uuid.UUID, quantity: int) -> QuoteRequest:
    if quote.option_id != option_id or quote.quantity != quantity:
        raise ConflictError(
            "This Idempotency-Key was already used for a different request.",
            code="idempotency_key_reused",
        )
    return quote
