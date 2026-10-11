"""Availability request and response for customers (FR-AV-1, FR-AV-2).

The response has exactly one field for both outcomes, so 'available' and 'not available' have
the same shape and carry no hint of the stock level (BR-1).
"""

import uuid

from pydantic import BaseModel, Field


class AvailabilityIn(BaseModel):
    option_id: uuid.UUID
    # strict: "50", 50.0 and true are rejected (FR-AV-3). The upper bound is checked by the
    # service against settings.availability_max_qty.
    quantity: int = Field(strict=True, ge=1)


class AvailabilityCustomerOut(BaseModel):
    available: bool
