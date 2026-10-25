"""Availability check (FR-AV-1..5). The answer is only yes/no, in the same shape (BR-1)."""

from fastapi import APIRouter, Depends

from app.api.deps import get_availability_service, get_current_customer
from app.modules.auth.service import CustomerPrincipal
from app.modules.availability.schemas import AvailabilityCustomerOut, AvailabilityIn
from app.modules.availability.service import AvailabilityService

router = APIRouter(tags=["customer availability"])


@router.post("/availability")
async def check_availability(
    body: AvailabilityIn,
    principal: CustomerPrincipal = Depends(get_current_customer),
    availability: AvailabilityService = Depends(get_availability_service),
) -> AvailabilityCustomerOut:
    """Checks are limited per option and per day (429 `availability_limit_reached`).
    Not available is a normal answer (`available: false`): the app then offers "we can
    order it for you", and the request is sent with `order_consent: true`."""
    available = await availability.check(
        customer_id=principal.customer_id,
        option_id=body.option_id,
        quantity=body.quantity,
        channel="app",
    )
    return AvailabilityCustomerOut(available=available)
