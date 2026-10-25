"""Sign-up, trial and approval on real Postgres: the pending_signups table, the code email in
the outbox, citext emails, and the access rule in the request guard's SQL.

Every test runs in a rolled-back transaction (see conftest.db).
"""

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app import container
from app.core.config import Settings
from app.core.exceptions import AccessDeniedError, UnauthenticatedError
from app.modules.customers.models import PendingSignup
from app.modules.customers.repository import CustomerRepository
from app.modules.notifications.models import OutboxMessage

pytestmark = pytest.mark.integration

EMAIL = "itest.signup@company.example"
PASSWORD = "trial password 1"
IP = "198.51.100.8"


async def _sign_up_and_verify(db: AsyncSession, settings: Settings) -> str:
    signups = container.build_signup_service(db, settings)
    await signups.signup(email=EMAIL, phone="+923001112222", password=PASSWORD, client_ip=IP)
    pending = (
        await db.execute(select(PendingSignup).where(PendingSignup.email == EMAIL.upper()))
    ).scalar_one()  # citext: found in any case
    message = (
        (
            await db.execute(
                select(OutboxMessage).where(
                    OutboxMessage.kind == "signup_code",
                    OutboxMessage.created_at >= pending.created_at,
                )
            )
        )
        .scalars()
        .all()
    )
    [payload] = [m.payload for m in message if m.payload["to"] == [EMAIL]]
    code = str(payload["subject"]).rsplit(" ", 1)[-1]
    issued = await signups.verify(email=EMAIL, code=code, password=PASSWORD)
    return issued.access_token


async def test_signup_creates_a_trial_customer(
    db: AsyncSession, integration_settings: Settings
) -> None:
    token = await _sign_up_and_verify(db, integration_settings)
    customer = await CustomerRepository(db).get_by_email(EMAIL.upper())
    assert customer is not None
    assert customer.approved_at is None and customer.trial_ends_at is not None
    assert (
        await db.execute(select(PendingSignup).where(PendingSignup.email == EMAIL))
    ).scalar_one_or_none() is None
    auth = container.build_auth_service(db, integration_settings)
    assert (await auth.authenticate_customer(token)).customer_id == customer.id


async def test_guard_sql_rejects_an_expired_trial_until_approved(
    db: AsyncSession, integration_settings: Settings
) -> None:
    token = await _sign_up_and_verify(db, integration_settings)
    auth = container.build_auth_service(db, integration_settings)
    customer = await CustomerRepository(db).get_by_email(EMAIL)
    assert customer is not None

    await db.execute(
        text("UPDATE customers SET trial_ends_at = now() - interval '1 minute' WHERE id = :id"),
        {"id": customer.id},
    )
    await db.refresh(customer)
    with pytest.raises(UnauthenticatedError):
        await auth.authenticate_customer(token)
    with pytest.raises(AccessDeniedError):
        await auth.login_customer(EMAIL, PASSWORD, client_ip=IP)

    admins = container.build_admin_account_service(db)
    admin = await admins.create(
        email="itest.approver@example.com", full_name="A", password=PASSWORD, role="admin"
    )
    await container.build_customer_admin_service(db, integration_settings).approve(
        customer.id, admin.id
    )
    assert (await auth.authenticate_customer(token)).customer_id == customer.id


async def test_admin_status_filter(db: AsyncSession, integration_settings: Settings) -> None:
    await _sign_up_and_verify(db, integration_settings)
    service = container.build_customer_admin_service(db, integration_settings)
    trial, _ = await service.search(q="itest.signup", status="trial")
    approved, _ = await service.search(q="itest.signup", status="approved")
    assert [c.email for c in trial] == [EMAIL] and approved == []
