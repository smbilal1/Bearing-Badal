"""Customer-facing customer operations. Always scoped to the authenticated customer (BR-5)."""

import uuid

from app.core.clock import Clock, utcnow
from app.core.exceptions import NotFoundError
from app.modules.customers.access import AccessStatus, access_status
from app.modules.customers.models import Customer
from app.modules.customers.repository import CustomerRepository


class CustomerService:
    def __init__(self, *, customers: CustomerRepository, clock: Clock = utcnow) -> None:
        self.customers = customers
        self.clock = clock

    async def get_profile(self, customer_id: uuid.UUID) -> tuple[Customer, AccessStatus]:
        customer = await self.customers.get(customer_id)
        if customer is None:
            raise NotFoundError("Customer not found.")
        return customer, access_status(customer, self.clock())
