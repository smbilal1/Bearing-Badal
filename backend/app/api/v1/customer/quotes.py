"""Quote requests and history for customers (FR-Q-1..5, FR-Q-7). Own quotes only (BR-5)."""

import uuid

from fastapi import APIRouter, Depends, Header, Query, Response, status

from app.api.deps import get_current_customer, get_email_kicker, get_quote_service
from app.email_dispatch import EmailKicker
from app.modules.auth.service import CustomerPrincipal
from app.modules.quotes.schemas import (
    QuoteCreateIn,
    QuoteCustomerOut,
    QuoteListCustomerOut,
    QuoteStatus,
)
from app.modules.quotes.service import MAX_PAGE_SIZE, QuoteService

router = APIRouter(prefix="/quotes", tags=["customer quotes"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_quote(
    body: QuoteCreateIn,
    response: Response,
    idempotency_key: str = Header(
        alias="Idempotency-Key",
        min_length=1,
        max_length=100,
        description="Unique per request (a new UUID per tap). Retries reuse the same key.",
    ),
    principal: CustomerPrincipal = Depends(get_current_customer),
    quotes: QuoteService = Depends(get_quote_service),
    emails: EmailKicker = Depends(get_email_kicker),
) -> QuoteCustomerOut:
    """201 with the new request; the business inbox is emailed with the customer's reply
    choice (`reply_via`: `email` or `whatsapp`).

    - Availability is re-checked on the server. If the quantity is **not available**, the
      request is refused with 409 `order_consent_required`, unless `order_consent` is true
      (the customer agreed that we order it for them); then it is created with
      `is_backorder: true`.
    - `reply_via: whatsapp` needs a phone number on the account (422 `phone_required`).
    - A retry with the same Idempotency-Key returns the original request with 200 instead of
      creating a second one; the same key with a different option, quantity or reply_via is
      a 409 `idempotency_key_reused`."""
    result = await quotes.create_quote(
        customer_id=principal.customer_id,
        option_id=body.option_id,
        quantity=body.quantity,
        idempotency_key=idempotency_key,
        channel="app",
        reply_via=body.reply_via,
        order_consent=body.order_consent,
        note=body.note,
    )
    if result.created:
        emails.kick()  # the business inbox alert, sent now instead of at the worker's next poll
    else:
        response.status_code = status.HTTP_200_OK
    return QuoteCustomerOut.model_validate(result.quote)


@router.get("")
async def list_quotes(
    status_filter: QuoteStatus | None = Query(default=None, alias="status"),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=MAX_PAGE_SIZE),
    principal: CustomerPrincipal = Depends(get_current_customer),
    quotes: QuoteService = Depends(get_quote_service),
) -> QuoteListCustomerOut:
    """Newest first."""
    items, total = await quotes.list_for_customer(
        principal.customer_id, status=status_filter, offset=offset, limit=limit
    )
    return QuoteListCustomerOut(
        items=[QuoteCustomerOut.model_validate(q) for q in items], total=total
    )


@router.get("/{quote_id}")
async def get_quote(
    quote_id: uuid.UUID,
    principal: CustomerPrincipal = Depends(get_current_customer),
    quotes: QuoteService = Depends(get_quote_service),
) -> QuoteCustomerOut:
    """404 for another customer's quote, exactly as for one that does not exist."""
    return QuoteCustomerOut.model_validate(
        await quotes.get_for_customer(principal.customer_id, quote_id)
    )
