import pytest

from app.core.exceptions import (
    AccessDeniedError,
    InvalidInputError,
    RateLimitedError,
    UnauthenticatedError,
)
from tests.fakes import World

PASSWORD = "correct horse battery"
IP = "10.0.0.1"


@pytest.fixture
def world() -> World:
    return World()


# --- Login and lockout (FR-AUTH-5) -----------------------------------------------------------


async def test_login_returns_tokens_that_authenticate(world: World) -> None:
    customer = await world.active_customer()
    issued = await world.auth_service().login_customer("acme@example.com", PASSWORD, client_ip=IP)

    principal = await world.auth_service().authenticate_customer(issued.access_token)
    assert principal.customer_id == customer.id
    assert issued.refresh_expires_at - world.clock() == world.policy.customer_refresh_ttl


async def test_email_is_case_insensitive(world: World) -> None:
    await world.active_customer()
    assert await world.auth_service().login_customer("  ACME@Example.com ", PASSWORD, client_ip=IP)


async def test_wrong_password_and_unknown_user_look_the_same(world: World) -> None:
    await world.active_customer()
    auth = world.auth_service()
    with pytest.raises(UnauthenticatedError) as wrong:
        await auth.login_customer("acme@example.com", "wrong password", client_ip=IP)
    with pytest.raises(UnauthenticatedError) as unknown:
        await auth.login_customer("nobody@example.com", "wrong password", client_ip=IP)
    assert (wrong.value.code, wrong.value.message) == (unknown.value.code, unknown.value.message)


async def test_customer_without_password_cannot_log_in(world: World) -> None:
    await world.customer_admin_service().create(email="newco@example.com", company_name="New Co")
    with pytest.raises(UnauthenticatedError):
        await world.auth_service().login_customer("newco@example.com", "", client_ip=IP)


async def test_lockout_applies_even_to_the_correct_password(world: World) -> None:
    await world.active_customer()
    auth = world.auth_service()
    for _ in range(world.policy.max_failures_per_user):
        with pytest.raises(UnauthenticatedError):
            await auth.login_customer("acme@example.com", "wrong password", client_ip=IP)

    with pytest.raises(RateLimitedError):
        await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)

    world.clock.advance(minutes=15)
    assert await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)


async def test_failures_are_committed_before_the_error(world: World) -> None:
    await world.active_customer()
    commits = world.uow.commits
    with pytest.raises(UnauthenticatedError):
        await world.auth_service().login_customer(
            "acme@example.com", "wrong password", client_ip=IP
        )
    assert world.uow.commits == commits + 1


async def test_successful_login_resets_the_failure_count(world: World) -> None:
    await world.active_customer()
    auth = world.auth_service()
    for _ in range(world.policy.max_failures_per_user - 1):
        with pytest.raises(UnauthenticatedError):
            await auth.login_customer("acme@example.com", "wrong password", client_ip=IP)
    await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)
    for _ in range(world.policy.max_failures_per_user - 1):
        with pytest.raises(UnauthenticatedError):
            await auth.login_customer("acme@example.com", "wrong password", client_ip=IP)
    assert await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)


async def test_lockout_per_ip_across_accounts(world: World) -> None:
    await world.active_customer()
    auth = world.auth_service()
    for i in range(world.policy.max_failures_per_ip):
        with pytest.raises(UnauthenticatedError):
            await auth.login_customer(f"guess{i}@example.com", "x", client_ip="203.0.113.9")
    with pytest.raises(RateLimitedError):
        await auth.login_customer("acme@example.com", PASSWORD, client_ip="203.0.113.9")
    assert await auth.login_customer(
        "acme@example.com", PASSWORD, client_ip=IP
    )  # other IPs unaffected


async def test_deactivated_customer_is_refused_only_with_the_right_password(world: World) -> None:
    customer = await world.active_customer()
    await world.customer_admin_service().deactivate(customer.id)
    auth = world.auth_service()
    with pytest.raises(UnauthenticatedError):
        await auth.login_customer("acme@example.com", "wrong password", client_ip=IP)
    with pytest.raises(AccessDeniedError) as denied:
        await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)
    assert denied.value.code == "account_disabled"


# --- First login with a setup code (Q1) ------------------------------------------------------


async def test_setup_code_works_once(world: World) -> None:
    _, setup = await world.customer_admin_service().create(
        email="acme@example.com", company_name="Acme"
    )
    auth = world.auth_service()
    issued = await auth.set_customer_password(
        "acme@example.com", setup.code, PASSWORD, client_ip=IP
    )
    assert await auth.authenticate_customer(issued.access_token)

    with pytest.raises(UnauthenticatedError):
        await auth.set_customer_password(
            "acme@example.com", setup.code, "another password", client_ip=IP
        )
    assert await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)


async def test_setup_code_ignores_case_and_separators(world: World) -> None:
    _, setup = await world.customer_admin_service().create(
        email="acme@example.com", company_name="Acme"
    )
    typed = setup.code.lower().replace("-", " ")
    assert await world.auth_service().set_customer_password(
        "acme@example.com", typed, PASSWORD, client_ip=IP
    )


async def test_expired_setup_code_is_rejected(world: World) -> None:
    _, setup = await world.customer_admin_service().create(
        email="acme@example.com", company_name="Acme"
    )
    world.clock.advance(days=7, seconds=1)
    with pytest.raises(UnauthenticatedError):
        await world.auth_service().set_customer_password(
            "acme@example.com", setup.code, PASSWORD, client_ip=IP
        )


async def test_wrong_setup_codes_count_toward_lockout(world: World) -> None:
    _, setup = await world.customer_admin_service().create(
        email="acme@example.com", company_name="Acme"
    )
    auth = world.auth_service()
    for _ in range(world.policy.max_failures_per_user):
        with pytest.raises(UnauthenticatedError):
            await auth.set_customer_password(
                "acme@example.com", "AAAA-BBBB-CCCC", PASSWORD, client_ip=IP
            )
    with pytest.raises(RateLimitedError):
        await auth.set_customer_password("acme@example.com", setup.code, PASSWORD, client_ip=IP)


async def test_short_password_is_rejected(world: World) -> None:
    _, setup = await world.customer_admin_service().create(
        email="acme@example.com", company_name="Acme"
    )
    with pytest.raises(InvalidInputError):
        await world.auth_service().set_customer_password(
            "acme@example.com", setup.code, "short", client_ip=IP
        )


# --- Sessions: rotation, reuse, logout (FR-AUTH-2, FR-AUTH-3) ---------------------------------


async def test_refresh_rotates_both_tokens(world: World) -> None:
    await world.active_customer()
    auth = world.auth_service()
    first = await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)
    second = await auth.refresh(first.refresh_token, kind="customer")

    assert await auth.authenticate_customer(second.access_token)
    with pytest.raises(UnauthenticatedError):
        await auth.authenticate_customer(first.access_token)


async def test_parallel_refresh_within_grace_does_not_log_the_user_out(world: World) -> None:
    await world.active_customer()
    auth = world.auth_service()
    first = await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)
    second = await auth.refresh(first.refresh_token, kind="customer")

    world.clock.advance(seconds=5)
    with pytest.raises(UnauthenticatedError):
        await auth.refresh(first.refresh_token, kind="customer")
    assert await auth.authenticate_customer(second.access_token)
    assert await auth.refresh(second.refresh_token, kind="customer")


async def test_reuse_after_grace_revokes_the_whole_family(world: World) -> None:
    await world.active_customer()
    auth = world.auth_service()
    first = await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)
    second = await auth.refresh(first.refresh_token, kind="customer")

    world.clock.advance(minutes=5)
    with pytest.raises(UnauthenticatedError):
        await auth.refresh(first.refresh_token, kind="customer")  # stolen token replayed
    with pytest.raises(UnauthenticatedError):
        await auth.authenticate_customer(second.access_token)
    with pytest.raises(UnauthenticatedError):
        await auth.refresh(second.refresh_token, kind="customer")


async def test_other_devices_survive_one_family_being_revoked(world: World) -> None:
    await world.active_customer()
    auth = world.auth_service()
    phone = await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)
    tablet = await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)
    principal = await auth.authenticate_customer(phone.access_token)
    await auth.logout(principal.family_id)

    with pytest.raises(UnauthenticatedError):
        await auth.authenticate_customer(phone.access_token)
    with pytest.raises(UnauthenticatedError):
        await auth.refresh(phone.refresh_token, kind="customer")
    assert await auth.authenticate_customer(tablet.access_token)


async def test_access_token_expires(world: World) -> None:
    await world.active_customer()
    auth = world.auth_service()
    issued = await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)
    world.clock.advance(minutes=15, seconds=1)
    with pytest.raises(UnauthenticatedError):
        await auth.authenticate_customer(issued.access_token)
    assert await auth.refresh(issued.refresh_token, kind="customer")


async def test_deactivation_blocks_the_next_request_and_refresh(world: World) -> None:
    customer = await world.active_customer()
    auth = world.auth_service()
    issued = await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)
    await world.customer_admin_service().deactivate(customer.id)

    with pytest.raises(UnauthenticatedError):
        await auth.authenticate_customer(issued.access_token)
    with pytest.raises(UnauthenticatedError):
        await auth.refresh(issued.refresh_token, kind="customer")


async def test_inactive_customer_is_refused_even_if_a_session_was_not_revoked(
    world: World,
) -> None:
    """The guard itself checks is_active, not only session revocation (FR-AUTH-2)."""
    customer = await world.active_customer()
    issued = await world.auth_service().login_customer("acme@example.com", PASSWORD, client_ip=IP)
    customer.is_active = False  # e.g. changed directly in the database
    with pytest.raises(UnauthenticatedError):
        await world.auth_service().authenticate_customer(issued.access_token)


async def test_last_used_is_written_at_most_every_few_minutes(world: World) -> None:
    await world.active_customer()
    auth = world.auth_service()
    issued = await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)
    await auth.authenticate_customer(issued.access_token)
    commits = world.uow.commits
    world.clock.advance(minutes=1)
    await auth.authenticate_customer(issued.access_token)
    assert world.uow.commits == commits
    world.clock.advance(minutes=5)
    await auth.authenticate_customer(issued.access_token)
    assert world.uow.commits == commits + 1


# --- Audiences are separate (FR-AUTH-7) ---------------------------------------------------------


async def test_customer_and_admin_tokens_are_not_interchangeable(world: World) -> None:
    await world.active_customer()
    await world.admin()
    auth = world.auth_service()
    customer = await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)
    admin = await auth.login_admin("owner@example.com", "admin password 1", client_ip=IP)

    with pytest.raises(UnauthenticatedError):
        await auth.authenticate_admin(customer.access_token)
    with pytest.raises(UnauthenticatedError):
        await auth.authenticate_customer(admin.access_token)
    with pytest.raises(UnauthenticatedError):
        await auth.refresh(customer.refresh_token, kind="admin")
    with pytest.raises(UnauthenticatedError):
        await auth.refresh(admin.refresh_token, kind="customer")


async def test_admin_sessions_are_short_and_carry_the_role(world: World) -> None:
    await world.admin(email="staff@example.com", role="staff")
    auth = world.auth_service()
    issued = await auth.login_admin("STAFF@example.com", "admin password 1", client_ip=IP)
    principal = await auth.authenticate_admin(issued.access_token)
    assert principal.role == "staff"
    assert not principal.is_admin
    assert issued.refresh_expires_at - world.clock() == world.policy.admin_refresh_ttl
