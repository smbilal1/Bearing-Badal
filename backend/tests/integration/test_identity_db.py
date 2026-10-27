"""Identity & access behaviour that only Postgres can prove: atomic upserts, citext, the partial
unique index, CHECK constraints, row locking and the guard's join on customers.is_active.

Every test runs in a rolled-back transaction (see conftest.db).
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from uuid_utils.compat import uuid7

from app import container
from app.core.config import Settings
from app.core.exceptions import ConflictError, RateLimitedError, UnauthenticatedError
from app.modules.app_config.repository import AppSettingRepository
from app.modules.auth.models import AuthSession
from app.modules.customers.models import CustomerPhone
from app.modules.customers.repository import CustomerRepository
from app.modules.rate_limit.repository import RateLimitRepository

pytestmark = pytest.mark.integration

PASSWORD = "correct horse battery"
IP = "198.51.100.7"


async def test_rate_limit_increment_is_an_atomic_upsert(db: AsyncSession) -> None:
    repo = RateLimitRepository(db)
    start = datetime(2026, 1, 1, 9, 0, tzinfo=UTC)
    expires = start + timedelta(minutes=15)
    assert await repo.increment("itest:k", start, expires) == 1
    assert await repo.increment("itest:k", start, expires) == 2
    assert await repo.count("itest:k", start) == 2
    await repo.reset("itest:k")
    assert await repo.count("itest:k", start) == 0

    await repo.increment("itest:old", start, start + timedelta(seconds=1))
    assert await repo.purge_expired(start + timedelta(minutes=1)) >= 1
    assert await repo.count("itest:old", start) == 0


async def test_emails_are_case_insensitive_and_unique(
    db: AsyncSession, integration_settings: Settings
) -> None:
    service = container.build_customer_admin_service(db, integration_settings)
    customer, _ = await service.create(email="itest.case@example.com", company_name="Case Co")
    found = await CustomerRepository(db).get_by_email("ITEST.CASE@Example.com")
    assert found is not None and found.id == customer.id

    with pytest.raises(ConflictError):
        await service.create(email="ITest.Case@example.com", company_name="Other")
    # The conflict only rolled back its savepoint; the session is still usable.
    assert await CustomerRepository(db).get(customer.id) is not None


async def test_active_phone_number_is_unique_but_reassignable(
    db: AsyncSession, integration_settings: Settings
) -> None:
    service = container.build_customer_admin_service(db, integration_settings)
    first, _ = await service.create(email="itest.first@example.com", company_name="First")
    second, _ = await service.create(email="itest.second@example.com", company_name="Second")
    phone = await service.add_phone(first.id, "+923009990001")

    with pytest.raises(ConflictError):
        await service.add_phone(second.id, "+923009990001")

    await service.deactivate_phone(first.id, phone.id)
    assert await service.add_phone(second.id, "+923009990001")


async def test_database_rejects_malformed_phone_numbers(
    db: AsyncSession, integration_settings: Settings
) -> None:
    service = container.build_customer_admin_service(db, integration_settings)
    customer, _ = await service.create(email="itest.phone@example.com", company_name="Phone Co")
    with pytest.raises(IntegrityError):
        async with db.begin_nested():
            db.add(CustomerPhone(id=uuid7(), customer_id=customer.id, phone_e164="03001234567"))


async def test_session_belongs_to_exactly_one_principal(db: AsyncSession) -> None:
    now = datetime.now(UTC)
    orphan = AuthSession(
        id=uuid7(),
        family_id=uuid7(),
        access_token_hash="itest-a",
        access_expires_at=now,
        refresh_token_hash="itest-r",
        expires_at=now,
    )
    with pytest.raises(IntegrityError):
        async with db.begin_nested():
            db.add(orphan)


async def test_full_session_lifecycle(db: AsyncSession, integration_settings: Settings) -> None:
    admin = container.build_customer_admin_service(db, integration_settings)
    auth = container.build_auth_service(db, integration_settings)
    customer, setup = await admin.create(email="itest.flow@example.com", company_name="Flow Co")

    issued = await auth.set_customer_password(
        "itest.flow@example.com", setup.code, PASSWORD, client_ip=IP
    )
    assert (await auth.authenticate_customer(issued.access_token)).customer_id == customer.id

    rotated = await auth.refresh(issued.refresh_token, kind="customer")  # SELECT ... FOR UPDATE
    with pytest.raises(UnauthenticatedError):
        await auth.authenticate_customer(issued.access_token)
    assert await auth.authenticate_customer(rotated.access_token)

    with pytest.raises(UnauthenticatedError):
        await auth.refresh(rotated.refresh_token, kind="admin")

    await admin.deactivate(customer.id)
    with pytest.raises(UnauthenticatedError):
        await auth.authenticate_customer(rotated.access_token)


async def test_guard_checks_is_active_even_without_revocation(
    db: AsyncSession, integration_settings: Settings
) -> None:
    admin = container.build_customer_admin_service(db, integration_settings)
    auth = container.build_auth_service(db, integration_settings)
    customer, setup = await admin.create(email="itest.guard@example.com", company_name="Guard Co")
    issued = await auth.set_customer_password(
        "itest.guard@example.com", setup.code, PASSWORD, client_ip=IP
    )

    await db.execute(
        text("UPDATE customers SET is_active = false WHERE id = :id"), {"id": customer.id}
    )
    with pytest.raises(UnauthenticatedError):
        await auth.authenticate_customer(issued.access_token)


async def test_lockout_uses_the_shared_counter_table(
    db: AsyncSession, integration_settings: Settings
) -> None:
    admin = container.build_customer_admin_service(db, integration_settings)
    auth = container.build_auth_service(db, integration_settings)
    _, setup = await admin.create(email="itest.lock@example.com", company_name="Lock Co")
    await auth.set_customer_password("itest.lock@example.com", setup.code, PASSWORD, client_ip=IP)

    for _ in range(integration_settings.login_max_failures):
        with pytest.raises(UnauthenticatedError):
            await auth.login_customer("itest.lock@example.com", "wrong password", client_ip=IP)
    with pytest.raises(RateLimitedError):
        await auth.login_customer("itest.lock@example.com", PASSWORD, client_ip=IP)


async def test_customer_search_escapes_wildcards(
    db: AsyncSession, integration_settings: Settings
) -> None:
    service = container.build_customer_admin_service(db, integration_settings)
    await service.create(email="itest.search1@example.com", company_name="Bearing 100% Co")
    await service.create(email="itest.search2@example.com", company_name="Bearing Hundred Co")
    items, total = await service.search(q="100%")
    assert total == 1 and items[0].email == "itest.search1@example.com"
    _, inactive_total = await service.search(q="itest.search", status="deactivated")
    assert inactive_total == 0


async def test_app_setting_upsert(db: AsyncSession) -> None:
    repo = AppSettingRepository(db)
    await repo.set_value("itest_key", "1.0.0")
    await repo.set_value("itest_key", "1.2.0")
    assert await repo.get_value("itest_key") == "1.2.0"


async def test_admin_accounts_and_sessions(
    db: AsyncSession, integration_settings: Settings
) -> None:
    accounts = container.build_admin_account_service(db)
    auth = container.build_auth_service(db, integration_settings)
    await accounts.create(
        email="itest.owner@example.com", full_name="Owner", password=PASSWORD, role="admin"
    )
    await accounts.create(
        email="itest.staff@example.com", full_name="Staff", password=PASSWORD, role="staff"
    )
    with pytest.raises(ConflictError):
        await accounts.create(
            email="ITEST.OWNER@example.com", full_name="Dup", password=PASSWORD, role="admin"
        )

    staff = await auth.login_admin("ITest.Staff@example.com", PASSWORD, client_ip=IP)
    principal = await auth.authenticate_admin(staff.access_token)
    assert principal.role == "staff"
    profile = await auth.get_admin_profile(principal.admin_id)
    assert profile.last_login_at is not None

    rotated = await auth.refresh(staff.refresh_token, kind="admin")
    assert (await auth.authenticate_admin(rotated.access_token)).role == "staff"

    # Audiences are separate in the real join queries too.
    customers = container.build_customer_admin_service(db, integration_settings)
    _, setup = await customers.create(email="itest.cross@example.com", company_name="Cross Co")
    customer = await auth.set_customer_password(
        "itest.cross@example.com", setup.code, PASSWORD, client_ip=IP
    )
    with pytest.raises(UnauthenticatedError):
        await auth.authenticate_customer(rotated.access_token)
    with pytest.raises(UnauthenticatedError):
        await auth.authenticate_admin(customer.access_token)
