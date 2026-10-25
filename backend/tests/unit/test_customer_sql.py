"""Customer SQL compiled for Postgres without a database: the access rule in the request guard
and the admin status filter. Behaviour against real Postgres: tests/integration."""

from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy.dialects import postgresql

from app.modules.auth.repository import AuthSessionRepository
from app.modules.customers.access import ACCESS_STATUSES, AccessStatus, access_status_clause
from app.modules.customers.repository import CustomerRepository, PendingSignupRepository
from tests.unit.test_catalog_sql import RecordingSession, as_session

NOW = datetime(2026, 10, 25, tzinfo=UTC)
PG = postgresql.dialect()  # type: ignore[no-untyped-call]


class _FirstResult:
    def first(self) -> None:
        return None


class GuardSession(RecordingSession):
    async def execute(self, statement: Any, params: Any = None) -> Any:
        await super().execute(statement, params)
        return _FirstResult()


async def test_request_guard_applies_the_access_rule() -> None:
    """Every request: active AND (approved OR trial not over)."""
    session = GuardSession()
    await AuthSessionRepository(as_session(session)).find_customer_session("hash", NOW)
    [sql] = session.sql
    assert "customers.is_active IS true" in sql
    assert "customers.approved_at IS NOT NULL OR customers.trial_ends_at > " in sql


@pytest.mark.parametrize("status", ACCESS_STATUSES)
async def test_admin_status_filter_compiles(status: AccessStatus) -> None:
    session = RecordingSession()
    await CustomerRepository(as_session(session)).search(
        q="acme",
        status=status,
        now=NOW,
        offset=0,
        limit=10,
    )
    assert all("customers.email ILIKE" in sql for sql in session.sql)
    clause = str(access_status_clause(status, NOW).compile(dialect=PG))
    assert clause in session.sql[0]


async def test_pending_signup_purge_compiles() -> None:
    session = RecordingSession()
    await PendingSignupRepository(as_session(session)).purge_expired(NOW)
    assert session.sql[0].startswith("DELETE FROM pending_signups WHERE")
