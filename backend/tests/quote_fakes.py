"""In-memory fakes for availability, quotes and the outbox (see tests/fakes.py).

They mirror the database rules the services rely on: 'missing stock row = not available',
unique (customer_id, idempotency_key), customer scoping, and the outbox lease. SQL-only
behaviour (SKIP LOCKED, the reference sequence, the real unique-violation race) is covered by
tests/unit/test_quote_sql.py and tests/integration/test_quotes_db.py.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.modules.availability.repository import AvailabilityRepository
from app.modules.customers.models import Customer
from app.modules.notifications.models import OutboxMessage
from app.modules.notifications.repository import OutboxRepository
from app.modules.quotes.models import QuoteRequest, QuoteStatusHistory
from app.modules.quotes.repository import QuoteAdminRow, QuoteFilters, QuoteRepository
from tests.catalog_fakes import CatalogStore


@dataclass
class QuoteStore:
    checks: list[dict[str, Any]] = field(default_factory=list)
    quotes: dict[uuid.UUID, QuoteRequest] = field(default_factory=dict)
    history: list[QuoteStatusHistory] = field(default_factory=list)
    outbox: dict[uuid.UUID, OutboxMessage] = field(default_factory=dict)
    next_reference: int = 1
    # Set to a quote to simulate a concurrent request with the same key committing first.
    concurrent_winner: QuoteRequest | None = None


class FakeAvailabilityRepository(AvailabilityRepository):
    def __init__(self, catalog: CatalogStore, store: QuoteStore) -> None:
        self.catalog = catalog
        self.store = store

    async def has_stock(self, option_id: uuid.UUID, quantity: int) -> bool:
        stock = self.catalog.stock.get(option_id)
        return stock is not None and stock.qty >= quantity

    async def record_check(self, **values: Any) -> None:
        self.store.checks.append(values)


class FakeQuoteRepository(QuoteRepository):
    def __init__(self, store: QuoteStore, customers: dict[uuid.UUID, Customer]) -> None:
        self.store = store
        self.customers = customers

    async def next_reference_number(self) -> int:
        n = self.store.next_reference
        self.store.next_reference += 1
        return n

    async def add(self, quote: QuoteRequest, history: QuoteStatusHistory) -> bool:
        winner = self.store.concurrent_winner
        if winner is not None:
            self.store.concurrent_winner = None
            self.store.quotes[winner.id] = winner
        if any(
            q.customer_id == quote.customer_id and q.idempotency_key == quote.idempotency_key
            for q in self.store.quotes.values()
        ):
            return False
        self.store.quotes[quote.id] = quote
        self.store.history.append(history)
        return True

    async def add_history(self, history: QuoteStatusHistory) -> None:
        self.store.history.append(history)

    async def get_by_idempotency_key(
        self, customer_id: uuid.UUID, idempotency_key: str
    ) -> QuoteRequest | None:
        return next(
            (
                q
                for q in self.store.quotes.values()
                if q.customer_id == customer_id and q.idempotency_key == idempotency_key
            ),
            None,
        )

    async def get_for_customer(
        self, customer_id: uuid.UUID, quote_id: uuid.UUID
    ) -> QuoteRequest | None:
        quote = self.store.quotes.get(quote_id)
        return quote if quote and quote.customer_id == customer_id else None

    def _newest_first(self, quotes: list[QuoteRequest]) -> list[QuoteRequest]:
        return sorted(quotes, key=lambda q: (q.created_at, q.id), reverse=True)

    async def list_for_customer(
        self, customer_id: uuid.UUID, *, status: str | None, offset: int, limit: int
    ) -> tuple[list[QuoteRequest], int]:
        items = self._newest_first(
            [
                q
                for q in self.store.quotes.values()
                if q.customer_id == customer_id and (status is None or q.status == status)
            ]
        )
        return items[offset : offset + limit], len(items)

    def _row(self, quote: QuoteRequest) -> QuoteAdminRow:
        customer = self.customers[quote.customer_id]
        return QuoteAdminRow(quote, customer.company_name, customer.email)

    async def get(self, quote_id: uuid.UUID) -> QuoteAdminRow | None:
        quote = self.store.quotes.get(quote_id)
        return self._row(quote) if quote else None

    async def get_for_update(self, quote_id: uuid.UUID) -> QuoteRequest | None:
        return self.store.quotes.get(quote_id)

    async def search(
        self, filters: QuoteFilters, *, offset: int, limit: int
    ) -> tuple[list[QuoteAdminRow], int]:
        def matches(q: QuoteRequest) -> bool:
            customer = self.customers[q.customer_id]
            parts = [q.reference, q.snapshot_bearing_number, customer.company_name, customer.email]
            text = " ".join(p for p in parts if p).lower()
            return (
                (filters.status is None or q.status == filters.status)
                and (filters.customer_id is None or q.customer_id == filters.customer_id)
                and (filters.supplier_id is None or q.supplier_id == filters.supplier_id)
                and (filters.channel is None or q.channel == filters.channel)
                and (filters.reply_via is None or q.reply_via == filters.reply_via)
                and (filters.is_backorder is None or q.is_backorder == filters.is_backorder)
                and (filters.created_from is None or q.created_at >= filters.created_from)
                and (filters.created_to is None or q.created_at < filters.created_to)
                and (not filters.q or filters.q.lower() in text)
            )

        items = self._newest_first([q for q in self.store.quotes.values() if matches(q)])
        return [self._row(q) for q in items[offset : offset + limit]], len(items)

    async def history(self, quote_id: uuid.UUID) -> list[QuoteStatusHistory]:
        return [h for h in self.store.history if h.quote_id == quote_id]


class FakeOutboxRepository(OutboxRepository):
    def __init__(self, store: QuoteStore) -> None:
        self.store = store

    async def add_all(self, messages: Sequence[OutboxMessage]) -> None:
        for message in messages:
            # Partial unique index: only rows that belong to a quote.
            if message.quote_id is not None and any(
                m.quote_id == message.quote_id and m.kind == message.kind
                for m in self.store.outbox.values()
            ):
                raise AssertionError("unique (quote_id, kind) violated")
            self.store.outbox[message.id] = message

    async def list_for_quote(self, quote_id: uuid.UUID) -> list[OutboxMessage]:
        return sorted(
            (m for m in self.store.outbox.values() if m.quote_id == quote_id),
            key=lambda m: (m.created_at, m.kind),
        )

    async def claim(
        self,
        *,
        channel: str,
        now: datetime,
        lease_until: datetime,
        max_attempts: int,
        limit: int,
    ) -> list[OutboxMessage]:
        due = sorted(
            (
                m
                for m in self.store.outbox.values()
                if m.channel == channel
                and m.attempts < max_attempts
                and (
                    (m.status == "pending" and m.next_attempt_at <= now)
                    or (
                        m.status == "sending"
                        and m.locked_until is not None
                        and m.locked_until < now
                    )
                )
            ),
            key=lambda m: m.next_attempt_at,
        )[:limit]
        for m in due:
            m.status, m.locked_until, m.attempts = "sending", lease_until, m.attempts + 1
        return due

    async def fail_abandoned(self, *, channel: str, now: datetime, max_attempts: int) -> int:
        count = 0
        for m in self.store.outbox.values():
            if (
                m.channel == channel
                and m.status == "sending"
                and m.locked_until is not None
                and m.locked_until < now
                and m.attempts >= max_attempts
            ):
                m.status, m.locked_until, count = "failed", None, count + 1
                m.last_error = "Gave up: the worker stopped while sending, too many times."
        return count

    async def finish(self, message_id: uuid.UUID, lease_until: datetime, **values: object) -> bool:
        m = self.store.outbox[message_id]
        if m.status != "sending" or m.locked_until != lease_until:
            return False
        m.locked_until = None
        for name, value in values.items():
            setattr(m, name, value)
        return True
