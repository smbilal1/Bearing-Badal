"""Customer-facing customer operations. Always scoped to the authenticated customer (BR-5)."""

import uuid

from app.core.exceptions import NotFoundError
from app.modules.customers.models import Customer
from app.modules.customers.repository import CustomerRepository


class CustomerService:
    def __init__(self, *, customers: CustomerRepository) -> None:
        self.customers = customers

    async def get_profile(self, customer_id: uuid.UUID) -> Customer:
        customer = await self.customers.get(customer_id)
        if customer is None:
            raise NotFoundError("Customer not found.")
        return customer
