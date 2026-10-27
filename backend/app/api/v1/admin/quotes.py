"""Quote requests (FR-ADM-5, FR-Q-6, FR-ADM-7 view).

Admins and staff can both list, view and change status: handling quotes is day-to-day staff
work. Every change is attributed in the status history.
"""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_admin, get_quote_admin_service
from app.modules.auth.service import AdminPrincipal
from app.modules.quotes.admin_service import MAX_PAGE_SIZE, QuoteAdminService
from app.modules.quotes.repository import QuoteFilters
from app.modules.quotes.schemas import (
    QuoteAdminOut,
    QuoteDetailAdminOut,
    QuoteEmailAdminOut,
    QuoteListAdminOut,
    QuoteStatus,
    QuoteStatusIn,
)

router = APIRouter(prefix="/quotes", tags=["admin quotes"])


@router.get("")
async def list_quotes(
    status: QuoteStatus | None = None,
    customer_id: uuid.UUID | None = None,
    supplier_id: uuid.UUID | None = None,
    channel: Literal["app", "whatsapp"] | None = Query(
        default=None, description="Where the request came from"
    ),
    reply_via: Literal["email", "whatsapp"] | None = Query(
        default=None, description="How the customer wants our reply"
    ),
    is_backorder: bool | None = Query(
        default=None, description="true: order requests (not in stock); false: quote requests"
    ),
    created_from: datetime | None = Query(default=None, description="Inclusive, ISO 8601"),
    created_to: datetime | None = Query(default=None, description="Exclusive, ISO 8601"),
    q: str | None = Query(
        default=None, max_length=100, description="Reference, bearing number, company or email"
    ),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=MAX_PAGE_SIZE),
    _: AdminPrincipal = Depends(get_current_admin),
    service: QuoteAdminService = Depends(get_quote_admin_service),
) -> QuoteListAdminOut:
    """Newest first."""
    items, total = await service.search(
        QuoteFilters(
            status=status,
            customer_id=customer_id,
            supplier_id=supplier_id,
            channel=channel,
            reply_via=reply_via,
            is_backorder=is_backorder,
            created_from=created_from,
            created_to=created_to,
            q=q,
        ),
        offset=offset,
        limit=limit,
    )
    return QuoteListAdminOut(items=[QuoteAdminOut.from_row(r) for r in items], total=total)


@router.get("/{quote_id}")
async def get_quote(
    quote_id: uuid.UUID,
    _: AdminPrincipal = Depends(get_current_admin),
    service: QuoteAdminService = Depends(get_quote_admin_service),
) -> QuoteDetailAdminOut:
    """The quote with its status history and email delivery status."""
    return QuoteDetailAdminOut.from_detail(await service.detail(quote_id))


@router.post("/{quote_id}/status")
async def change_status(
    quote_id: uuid.UUID,
    body: QuoteStatusIn,
    principal: AdminPrincipal = Depends(get_current_admin),
    service: QuoteAdminService = Depends(get_quote_admin_service),
) -> QuoteDetailAdminOut:
    """requested -> quoted -> closed; cancelled from requested or quoted. closed and cancelled
    are final. 409 `invalid_status_transition` or `status_unchanged` otherwise."""
    detail = await service.change_status(
        quote_id, body.status, admin_id=principal.admin_id, note=body.note
    )
    return QuoteDetailAdminOut.from_detail(detail)


@router.get("/{quote_id}/emails")
async def quote_emails(
    quote_id: uuid.UUID,
    _: AdminPrincipal = Depends(get_current_admin),
    service: QuoteAdminService = Depends(get_quote_admin_service),
) -> list[QuoteEmailAdminOut]:
    """Delivery status of the quote's emails (FR-ADM-7). Resend comes in B6."""
    return [QuoteEmailAdminOut.from_model(m) for m in await service.emails(quote_id)]
