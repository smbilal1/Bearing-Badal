import uuid

import pytest

from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.modules.customers.admin_service import normalize_phone
from tests.fakes import World

PASSWORD = "correct horse battery"
IP = "10.0.0.1"


@pytest.fixture
def world() -> World:
    return World()


async def test_create_stores_only_hashes_and_returns_a_setup_code(world: World) -> None:
    customer, setup = await world.customer_admin_service().create(
        username="Acme.Traders", company_name=" Acme Traders "
    )
    assert customer.username == "acme.traders"
    assert customer.company_name == "Acme Traders"
    assert customer.password_hash is None
    assert customer.setup_code_hash is not None
    assert setup.code not in customer.setup_code_hash
    assert setup.expires_at == world.clock() + world.policy.setup_code_ttl


async def test_duplicate_username_is_a_conflict(world: World) -> None:
    service = world.customer_admin_service()
    await service.create(username="acme", company_name="Acme")
    with pytest.raises(ConflictError):
        await service.create(username="ACME", company_name="Other")


@pytest.mark.parametrize("username", ["ab", "has space", "-starts-with-dash", "x" * 65])
async def test_invalid_usernames(world: World, username: str) -> None:
    with pytest.raises(InvalidInputError):
        await world.customer_admin_service().create(username=username, company_name="Acme")


async def test_reset_credential_signs_out_and_issues_a_new_code(world: World) -> None:
    customer = await world.active_customer()
    auth = world.auth_service()
    issued = await auth.login_customer("acme", PASSWORD, client_ip=IP)

    new_setup = await world.customer_admin_service().reset_credential(customer.id)

    with pytest.raises(Exception):  # noqa: B017  (session revoked)
        await auth.authenticate_customer(issued.access_token)
    with pytest.raises(Exception):  # noqa: B017  (password cleared)
        await auth.login_customer("acme", PASSWORD, client_ip=IP)
    assert await auth.set_customer_password(
        "acme", new_setup.code, "a brand new password", client_ip=IP
    )


async def test_activate_after_deactivate_restores_login(world: World) -> None:
    customer = await world.active_customer()
    service = world.customer_admin_service()
    await service.deactivate(customer.id)
    assert customer.deactivated_at is not None
    await service.activate(customer.id)
    assert customer.is_active and customer.deactivated_at is None
    assert await world.auth_service().login_customer("acme", PASSWORD, client_ip=IP)


async def test_update_only_allows_profile_fields(world: World) -> None:
    customer = await world.active_customer()
    service = world.customer_admin_service()
    updated = await service.update(customer.id, {"contact_name": "Ali", "notes": "VIP"})
    assert (updated.contact_name, updated.notes) == ("Ali", "VIP")
    with pytest.raises(InvalidInputError):
        await service.update(customer.id, {"password_hash": "x"})
    with pytest.raises(InvalidInputError):
        await service.update(customer.id, {"company_name": "  "})


async def test_unknown_customer_is_not_found(world: World) -> None:
    with pytest.raises(NotFoundError):
        await world.customer_admin_service().deactivate(uuid.uuid4())


# --- WhatsApp numbers ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("+92 300-1234567", "+923001234567"),
        ("0092 (300) 1234567", "+923001234567"),
        ("+44 20 7946 0958", "+442079460958"),
    ],
)
def test_phone_normalisation(raw: str, expected: str) -> None:
    assert normalize_phone(raw) == expected


@pytest.mark.parametrize("raw", ["03001234567", "+0300123456", "+92abc", "+1234"])
def test_invalid_phones(raw: str) -> None:
    with pytest.raises(InvalidInputError):
        normalize_phone(raw)


async def test_active_number_belongs_to_one_customer(world: World) -> None:
    service = world.customer_admin_service()
    first = await world.active_customer("first")
    second = await world.active_customer("second")
    phone = await service.add_phone(first.id, "+923001234567")

    with pytest.raises(ConflictError):
        await service.add_phone(second.id, "+92 300 1234567")

    await service.deactivate_phone(first.id, phone.id)
    assert await service.add_phone(second.id, "+923001234567")


async def test_phone_operations_are_scoped_to_the_customer(world: World) -> None:
    service = world.customer_admin_service()
    first = await world.active_customer("first")
    second = await world.active_customer("second")
    phone = await service.add_phone(first.id, "+923001234567")
    with pytest.raises(NotFoundError):
        await service.deactivate_phone(second.id, phone.id)
