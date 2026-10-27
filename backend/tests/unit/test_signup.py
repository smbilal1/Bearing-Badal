"""Self sign-up, email codes, the 7-day trial and admin approval (service and HTTP level)."""

from collections.abc import AsyncIterator
from dataclasses import replace

import httpx
import pytest
from pydantic import ValidationError

from app.api import deps
from app.core.exceptions import (
    AccessDeniedError,
    ConflictError,
    InvalidInputError,
    RateLimitedError,
    UnauthenticatedError,
)
from app.main import create_app
from tests.conftest import make_settings, start_client
from tests.fakes import World

EMAIL = "new@company.com"
PASSWORD = "trial password 1"
PHONE = "+92 300 1234567"
IP = "10.0.0.9"


@pytest.fixture
def world() -> World:
    return World()


def code_emails(world: World, email: str = EMAIL) -> list[dict[str, object]]:
    return [
        m.payload
        for m in world.quotes.outbox.values()
        if m.kind == "signup_code" and m.payload["to"] == [email]
    ]


async def signup(world: World, email: str = EMAIL, password: str = PASSWORD) -> None:
    await world.signup_service().signup(email=email, phone=PHONE, password=password, client_ip=IP)


# --- Sign-up and verification ------------------------------------------------------------


async def test_signup_emails_a_code_and_creates_nothing_yet(world: World) -> None:
    await signup(world, email="  New@Company.com ")
    [email] = code_emails(world)
    code = world.last_signup_code(EMAIL)
    assert len(code) == 6 and code.isdigit()
    assert code in str(email["body_text"])
    assert world.customers.rows == {}  # no account until the email is verified
    pending = world.pending_signups.rows[EMAIL]
    assert pending.phone_e164 == "+923001234567"
    assert code not in pending.code_hash and PASSWORD not in pending.password_hash


async def test_verify_creates_a_trial_account_and_logs_in(world: World) -> None:
    await signup(world)
    issued = await world.signup_service().verify(
        email="NEW@company.com", code=world.last_signup_code(EMAIL), password=PASSWORD
    )
    customer = await world.customers.get_by_email(EMAIL)
    assert customer is not None
    assert customer.email_verified_at == world.clock()
    assert customer.trial_ends_at == world.clock() + world.signup_policy.trial
    assert customer.approved_at is None and customer.company_name is None
    assert customer.created_by is None
    assert world.pending_signups.rows == {}
    principal = await world.auth_service().authenticate_customer(issued.access_token)
    assert principal.customer_id == customer.id
    # And the normal login works with the same password.
    assert await world.auth_service().login_customer(EMAIL, PASSWORD, client_ip=IP)


async def test_wrong_code_or_password_is_rejected_and_counted(world: World) -> None:
    await signup(world)
    code = world.last_signup_code(EMAIL)
    service = world.signup_service()
    wrong = "000000" if code != "000000" else "111111"
    for bad_code, bad_password in ((wrong, PASSWORD), (code, "someone else's pw")):
        with pytest.raises(UnauthenticatedError) as exc:
            await service.verify(email=EMAIL, code=bad_code, password=bad_password)
        assert exc.value.code == "invalid_code"
    assert world.pending_signups.rows[EMAIL].attempts == 2
    assert world.uow.commits >= 2  # each failure is committed, so it survives the error


async def test_code_stops_working_after_too_many_wrong_tries(world: World) -> None:
    await signup(world)
    code = world.last_signup_code(EMAIL)
    service = world.signup_service()
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(world.signup_policy.max_attempts):
        with pytest.raises(UnauthenticatedError):
            await service.verify(email=EMAIL, code=wrong, password=PASSWORD)
    with pytest.raises(UnauthenticatedError):  # even the right code is dead now
        await service.verify(email=EMAIL, code=code, password=PASSWORD)

    # A new code works again.
    world.clock.advance(seconds=61)
    await service.resend(email=EMAIL, client_ip=IP)
    assert await service.verify(email=EMAIL, code=world.last_signup_code(EMAIL), password=PASSWORD)


async def test_code_expires(world: World) -> None:
    await signup(world)
    code = world.last_signup_code(EMAIL)
    world.clock.advance(minutes=11)
    with pytest.raises(UnauthenticatedError):
        await world.signup_service().verify(email=EMAIL, code=code, password=PASSWORD)


async def test_unknown_email_looks_like_a_wrong_code(world: World) -> None:
    with pytest.raises(UnauthenticatedError) as exc:
        await world.signup_service().verify(email="nobody@x.com", code="123456", password=PASSWORD)
    assert exc.value.code == "invalid_code"


async def test_signing_up_again_replaces_the_code_and_password(world: World) -> None:
    """A re-submitted sign-up (e.g. by someone else, with their password) cannot hijack the
    first code: verify needs the password of the latest sign-up."""
    await signup(world)
    first_code = world.last_signup_code(EMAIL)
    world.clock.advance(seconds=61)
    await signup(world, password="attacker password")
    second_code = world.last_signup_code(EMAIL)
    service = world.signup_service()

    with pytest.raises(UnauthenticatedError):  # old code is gone
        await service.verify(email=EMAIL, code=first_code, password=PASSWORD)
    with pytest.raises(UnauthenticatedError):  # new code, but not with the old password
        await service.verify(email=EMAIL, code=second_code, password=PASSWORD)


async def test_resend_cooldown_and_hourly_cap(world: World) -> None:
    await signup(world)
    service = world.signup_service()
    await service.resend(email=EMAIL, client_ip=IP)  # within a minute: nothing new is sent
    assert len(code_emails(world)) == 1
    for _ in range(world.signup_policy.codes_per_email_per_hour - 2):
        world.clock.advance(seconds=61)
        await service.resend(email=EMAIL, client_ip=IP)
    assert len(code_emails(world)) == world.signup_policy.codes_per_email_per_hour - 1
    world.clock.advance(seconds=61)
    with pytest.raises(RateLimitedError):
        await service.resend(email=EMAIL, client_ip=IP)


async def test_resend_without_a_pending_signup_is_silent(world: World) -> None:
    await world.signup_service().resend(email="nobody@x.com", client_ip=IP)
    await world.signup_service().resend(email="not an email", client_ip=IP)
    assert code_emails(world, "nobody@x.com") == []


async def test_existing_account_gets_no_code_and_no_error(world: World) -> None:
    """Sign-up must not reveal which emails are registered."""
    await world.active_customer(email=EMAIL)
    await signup(world)  # no exception
    assert code_emails(world) == []
    assert world.pending_signups.rows == {}


async def test_per_ip_limit(world: World) -> None:
    service = world.signup_service()
    for i in range(world.signup_policy.signups_per_ip_per_hour):
        await service.signup(email=f"u{i}@co.com", phone=PHONE, password=PASSWORD, client_ip=IP)
    with pytest.raises(RateLimitedError):
        await service.signup(email="one@more.com", phone=PHONE, password=PASSWORD, client_ip=IP)
    await service.signup(email="one@more.com", phone=PHONE, password=PASSWORD, client_ip="1.2.3.4")


@pytest.mark.parametrize(
    ("email", "phone", "password", "code"),
    [
        ("not-an-email", PHONE, PASSWORD, "invalid_email"),
        (EMAIL, "0300 1234567", PASSWORD, "invalid_phone"),
        (EMAIL, PHONE, "short", "weak_password"),
    ],
)
async def test_signup_validation(
    world: World, email: str, phone: str, password: str, code: str
) -> None:
    with pytest.raises(InvalidInputError) as exc:
        await world.signup_service().signup(
            email=email, phone=phone, password=password, client_ip=IP
        )
    assert exc.value.code == code


async def test_verify_after_an_admin_created_the_same_email_is_a_conflict(world: World) -> None:
    await signup(world)
    code = world.last_signup_code(EMAIL)
    await world.customer_admin_service().create(email=EMAIL)
    with pytest.raises(ConflictError) as exc:
        await world.signup_service().verify(email=EMAIL, code=code, password=PASSWORD)
    assert exc.value.code == "email_taken"


async def test_expired_pending_signups_are_purged(world: World) -> None:
    await signup(world)
    assert await world.pending_signups.purge_expired(world.clock()) == 0
    world.clock.advance(minutes=11)
    assert await world.pending_signups.purge_expired(world.clock()) == 1


# --- Trial and approval ------------------------------------------------------------------


async def test_trial_gives_access_until_it_ends(world: World) -> None:
    await world.signed_up_customer(EMAIL, PASSWORD)
    auth = world.auth_service()
    issued = await auth.login_customer(EMAIL, PASSWORD, client_ip=IP)

    world.clock.advance(days=6, hours=23)
    refreshed = await auth.refresh(issued.refresh_token, kind="customer")  # still in the trial
    assert await auth.authenticate_customer(refreshed.access_token)

    world.clock.advance(hours=2)  # trial over, not approved
    with pytest.raises(UnauthenticatedError):  # the very next request
        await auth.authenticate_customer(refreshed.access_token)
    with pytest.raises(UnauthenticatedError):  # refresh cannot extend it
        await auth.refresh(refreshed.refresh_token, kind="customer")
    with pytest.raises(AccessDeniedError) as exc:  # login says why
        await auth.login_customer(EMAIL, PASSWORD, client_ip=IP)
    assert exc.value.code == "trial_expired"


async def test_approval_gives_lasting_access(world: World) -> None:
    customer = await world.signed_up_customer(EMAIL, PASSWORD)
    admin = await world.admin()
    service = world.customer_admin_service()
    assert service.access_status(customer) == "trial"

    world.clock.advance(days=8)
    assert service.access_status(customer) == "trial_expired"
    await service.approve(customer.id, admin.id)
    assert (customer.approved_at, customer.approved_by) == (world.clock(), admin.id)
    assert service.access_status(customer) == "approved"
    assert await world.auth_service().login_customer(EMAIL, PASSWORD, client_ip=IP)

    approved_at = customer.approved_at
    world.clock.advance(days=1)
    await service.approve(customer.id, admin.id)  # again: no change
    assert customer.approved_at == approved_at


async def test_deactivation_beats_approval(world: World) -> None:
    customer = await world.signed_up_customer(EMAIL, PASSWORD)
    admin = await world.admin()
    service = world.customer_admin_service()
    await service.approve(customer.id, admin.id)
    await service.deactivate(customer.id)
    assert service.access_status(customer) == "deactivated"
    with pytest.raises(AccessDeniedError) as exc:
        await world.auth_service().login_customer(EMAIL, PASSWORD, client_ip=IP)
    assert exc.value.code == "account_disabled"


async def test_admin_list_filters_by_access_status(world: World) -> None:
    approved = await world.active_customer()
    trial = await world.signed_up_customer("trial@co.com")
    world.clock.advance(days=8)
    expired = await world.customers.get_by_email("trial@co.com")
    fresh = await world.signed_up_customer("fresh@co.com")
    service = world.customer_admin_service()

    async def emails(status: str | None) -> set[str]:
        items, _ = await service.search(status=status)  # type: ignore[arg-type]
        return {c.email for c in items}

    assert expired is trial
    assert await emails("approved") == {approved.email}
    assert await emails("trial") == {fresh.email}
    assert await emails("trial_expired") == {trial.email}
    assert await emails(None) == {approved.email, trial.email, fresh.email}


# --- HTTP --------------------------------------------------------------------------------


@pytest.fixture
async def client(world: World) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(make_settings())
    app.dependency_overrides[deps.get_auth_service] = world.auth_service
    app.dependency_overrides[deps.get_signup_service] = world.signup_service
    app.dependency_overrides[deps.get_customer_service] = world.customer_service
    app.dependency_overrides[deps.get_customer_admin_service] = world.customer_admin_service
    async for c in start_client(app):
        yield c


async def test_signup_journey_over_http(client: httpx.AsyncClient, world: World) -> None:
    api = "/api/v1/customer/auth"
    body = {"email": EMAIL, "phone": PHONE, "password": PASSWORD}

    accepted = await client.post(f"{api}/signup", json=body)
    assert accepted.status_code == 202, accepted.text
    assert accepted.json()["code_expires_in_seconds"] == 600

    # The same answer for an email that already has an account.
    await world.active_customer(email="taken@company.com")
    taken = await client.post(f"{api}/signup", json={**body, "email": "taken@company.com"})
    assert (taken.status_code, taken.json()) == (202, accepted.json())

    wrong = await client.post(
        f"{api}/verify-email", json={"email": EMAIL, "code": "000000x", "password": PASSWORD}
    )
    assert (wrong.status_code, wrong.json()["code"]) == (401, "invalid_code")

    verified = await client.post(
        f"{api}/verify-email",
        json={"email": EMAIL, "code": world.last_signup_code(EMAIL), "password": PASSWORD},
    )
    assert verified.status_code == 200, verified.text
    token = {"Authorization": f"Bearer {verified.json()['access_token']}"}

    me = (await client.get("/api/v1/customer/me", headers=token)).json()
    assert me["email"] == EMAIL and me["phone"] == "+923001234567"
    assert me["access_status"] == "trial"
    assert me["trial_ends_at"] is not None
    assert me["company_name"] is None

    resend = await client.post(f"{api}/resend-code", json={"email": "nobody@x.com"})
    assert resend.status_code == 202

    bad = await client.post(f"{api}/signup", json={**body, "email": "nope"})
    assert bad.status_code == 422


async def test_trial_expiry_and_approval_over_http(client: httpx.AsyncClient, world: World) -> None:
    customer = await world.signed_up_customer(EMAIL, PASSWORD)
    await world.admin(email="admin@example.com")
    world.clock.advance(days=8)
    admin_login = await client.post(
        "/api/v1/admin/auth/login",
        json={"email": "admin@example.com", "password": "admin password 1"},
    )
    admin = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    login = {"email": EMAIL, "password": PASSWORD}
    blocked = await client.post("/api/v1/customer/auth/login", json=login)
    assert (blocked.status_code, blocked.json()["code"]) == (403, "trial_expired")

    pending = await client.get(
        "/api/v1/admin/customers", headers=admin, params={"status": "trial_expired"}
    )
    [row] = pending.json()["items"]
    assert (row["email"], row["access_status"], row["signed_up"]) == (EMAIL, "trial_expired", True)

    approved = await client.post(f"/api/v1/admin/customers/{customer.id}/approve", headers=admin)
    assert approved.status_code == 200
    assert approved.json()["access_status"] == "approved"

    allowed = await client.post("/api/v1/customer/auth/login", json=login)
    assert allowed.status_code == 200
    me = await client.get(
        "/api/v1/customer/me",
        headers={"Authorization": f"Bearer {allowed.json()['access_token']}"},
    )
    assert (me.json()["access_status"], me.json()["trial_ends_at"]) == ("approved", None)


async def test_staff_cannot_approve(client: httpx.AsyncClient, world: World) -> None:
    customer = await world.signed_up_customer(EMAIL, PASSWORD)
    await world.admin(email="staff@example.com", role="staff")
    staff_login = await client.post(
        "/api/v1/admin/auth/login",
        json={"email": "staff@example.com", "password": "admin password 1"},
    )
    staff = {"Authorization": f"Bearer {staff_login.json()['access_token']}"}
    response = await client.post(f"/api/v1/admin/customers/{customer.id}/approve", headers=staff)
    assert (response.status_code, response.json()["code"]) == (403, "admin_role_required")


async def test_fixed_test_code_is_used_when_configured() -> None:
    """TEMPORARY setting while no email account exists (SIGNUP_TEST_CODE)."""
    world = World()
    world.signup_policy = replace(world.signup_policy, test_code="000000")
    signups = world.signup_service()
    await signups.signup(
        email="t@company.com", phone="+923001112222", password=PASSWORD, client_ip=IP
    )
    assert world.last_signup_code("t@company.com") == "000000"
    issued = await signups.verify(email="t@company.com", code="000000", password=PASSWORD)
    assert issued.access_token


def test_test_code_is_refused_in_prod() -> None:
    with pytest.raises(ValidationError):
        make_settings(env="prod", signup_test_code="000000")
    with pytest.raises(ValidationError):
        make_settings(signup_test_code="12ab")
    assert make_settings(signup_test_code="000000").signup_test_code == "000000"
