"""Quote management for admins and staff (FR-ADM-5, FR-Q-6, FR-ADM-7 view): list, filter,
search, detail with status history and email delivery status, and status changes.

Every status change is timestamped, attributed and written to quote_status_history.
"""

import uuid
from dataclasses import dataclass, replace
from datetime import datetime

from app.core.clock import Clock, utcnow
from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.core.uow import UnitOfWork
from app.modules.notifications.models import OutboxMessage
from app.modules.notifications.repository import OutboxRepository
from app.modules.quotes.models import (
    QUOTE_STATUSES,
    REPLY_CHANNELS,
    QuoteRequest,
    QuoteStatusHistory,
)
from app.modules.quotes.repository import QuoteAdminRow, QuoteFilters, QuoteRepository
from app.modules.quotes.status import ALLOWED_TRANSITIONS, can_transition

MAX_PAGE_SIZE = 100
MAX_NOTE_LENGTH = 1000
CHANNELS = ("app", "whatsapp")


@dataclass(frozen=True)
class QuoteDetail:
    row: QuoteAdminRow
    history: list[QuoteStatusHistory]
    emails: list[OutboxMessage]


class QuoteAdminService:
    def __init__(
        self,
        *,
        uow: UnitOfWork,
        quotes: QuoteRepository,
        outbox: OutboxRepository,
        clock: Clock = utcnow,
    ) -> None:
        self.uow = uow
        self.quotes = quotes
        self.outbox = outbox
        self.clock = clock

    async def search(
        self, filters: QuoteFilters, *, offset: int = 0, limit: int = 50
    ) -> tuple[list[QuoteAdminRow], int]:
        if filters.status is not None and filters.status not in QUOTE_STATUSES:
            raise InvalidInputError("Unknown status.", code="invalid_status")
        if filters.channel is not None and filters.channel not in CHANNELS:
            raise InvalidInputError("Unknown channel.", code="invalid_channel")
        if filters.reply_via is not None and filters.reply_via not in REPLY_CHANNELS:
            raise InvalidInputError("Unknown reply channel.", code="invalid_reply_via")
        if (
            filters.created_from is not None
            and filters.created_to is not None
            and filters.created_from >= filters.created_to
        ):
            raise InvalidInputError("created_from must be before created_to.")
        q = (filters.q or "").strip() or None
        return await self.quotes.search(
            replace(filters, q=q),
            offset=max(offset, 0),
            limit=min(max(limit, 1), MAX_PAGE_SIZE),
        )

    async def detail(self, quote_id: uuid.UUID) -> QuoteDetail:
        row = await self.quotes.get(quote_id)
        if row is None:
            raise NotFoundError("Quote request not found.", code="quote_not_found")
        return QuoteDetail(
            row=row,
            history=await self.quotes.history(quote_id),
            emails=await self.outbox.list_for_quote(quote_id),
        )

    async def emails(self, quote_id: uuid.UUID) -> list[OutboxMessage]:
        return (await self.detail(quote_id)).emails

    async def change_status(
        self,
        quote_id: uuid.UUID,
        to_status: str,
        *,
        admin_id: uuid.UUID,
        note: str | None = None,
    ) -> QuoteDetail:
        if to_status not in QUOTE_STATUSES:
            raise InvalidInputError("Unknown status.", code="invalid_status")
        clean_note = " ".join((note or "").split()) or None
        if clean_note is not None and len(clean_note) > MAX_NOTE_LENGTH:
            raise InvalidInputError(f"The note is longer than {MAX_NOTE_LENGTH} characters.")

        quote = await self.quotes.get_for_update(quote_id)
        if quote is None:
            raise NotFoundError("Quote request not found.", code="quote_not_found")
        if quote.status == to_status:
            raise ConflictError(f"The quote is already {to_status}.", code="status_unchanged")
        if not can_transition(quote.status, to_status):
            allowed = ", ".join(sorted(ALLOWED_TRANSITIONS[quote.status])) or "none (final)"
            raise ConflictError(
                f"Cannot change status from {quote.status} to {to_status}. Allowed: {allowed}.",
                code="invalid_status_transition",
            )

        now = self.clock()
        await self.quotes.add_history(
            QuoteStatusHistory(
                quote_id=quote.id,
                from_status=quote.status,
                to_status=to_status,
                changed_by_admin_id=admin_id,
                note=clean_note,
                created_at=now,
            )
        )
        _apply_status(quote, to_status, now)
        await self.uow.commit()
        return await self.detail(quote.id)


def _apply_status(quote: QuoteRequest, to_status: str, now: datetime) -> None:
    quote.status = to_status
    quote.updated_at = now
    if to_status == "quoted":
        quote.quoted_at = now
    elif to_status in ("closed", "cancelled"):
        quote.closed_at = now
