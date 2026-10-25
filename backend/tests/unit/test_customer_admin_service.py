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
    admin = await world.admin()
    customer, setup = await world.customer_admin_service().create(
        email=" Buyer@Acme.example ", company_name=" Acme  Traders ", created_by=admin.id
    )
    assert customer.email == "buyer@acme.example"
    assert customer.company_name == "Acme Traders"
    # Admin-created customers are approved at once: no trial.
    assert (customer.approved_at, customer.approved_by) == (world.clock(), admin.id)
    assert customer.trial_ends_at is None
    assert world.customer_admin_service().access_status(customer) == "approved"
    assert customer.password_hash is None
    assert customer.setup_code_hash is not None
    assert setup.code not in customer.setup_code_hash
    assert setup.expires_at == world.clock() + world.policy.setup_code_ttl


async def test_duplicate_email_is_a_conflict(world: World) -> None:
    service = world.customer_admin_service()
    await service.create(email="buyer@acme.example", company_name="Acme")
    with pytest.raises(ConflictError) as exc:
        await service.create(email="BUYER@acme.example", company_name="Other")
    assert exc.value.code == "email_taken"


@pytest.mark.parametrize("email", ["", "no-at-sign", "a@b", "two words@x.example", "x@@y.example"])
async def test_invalid_emails(world: World, email: str) -> None:
    with pytest.raises(InvalidInputError):
        await world.customer_admin_service().create(email=email, company_name="Acme")


async def test_company_name_is_optional(world: World) -> None:
    customer, _ = await world.customer_admin_service().create(email="solo@example.com")
    assert customer.company_name is None


async def test_reset_credential_signs_out_and_issues_a_new_code(world: World) -> None:
    customer = await world.active_customer()
    auth = world.auth_service()
    issued = await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)

    new_setup = await world.customer_admin_service().reset_credential(customer.id)

    with pytest.raises(Exception):  # noqa: B017  (session revoked)
        await auth.authenticate_customer(issued.access_token)
    with pytest.raises(Exception):  # noqa: B017  (password cleared)
        await auth.login_customer("acme@example.com", PASSWORD, client_ip=IP)
    assert await auth.set_customer_password(
        "acme@example.com", new_setup.code, "a brand new password", client_ip=IP
    )


async def test_activate_after_deactivate_restores_login(world: World) -> None:
    customer = await world.active_customer()
    service = world.customer_admin_service()
    await service.deactivate(customer.id)
    assert customer.deactivated_at is not None
    await service.activate(customer.id)
    assert customer.is_active and customer.deactivated_at is None
    assert await world.auth_service().login_customer("acme@example.com", PASSWORD, client_ip=IP)


async def test_update_only_allows_profile_fields(world: World) -> None:
    customer = await world.active_customer()
    service = world.customer_admin_service()
    updated = await service.update(customer.id, {"contact_name": "Ali", "notes": "VIP"})
    assert (updated.contact_name, updated.notes) == ("Ali", "VIP")
    with pytest.raises(InvalidInputError):
        await service.update(customer.id, {"password_hash": "x"})
    cleared = await service.update(customer.id, {"company_name": "  ", "phone": "+92 300 1234567"})
    assert (cleared.company_name, cleared.phone_e164) == (None, "+923001234567")


async def test_changing_the_email_changes_the_login(world: World) -> None:
    customer = await world.active_customer()
    await world.active_customer(email="taken@example.com")
    service = world.customer_admin_service()
    with pytest.raises(ConflictError):
        await service.update(customer.id, {"email": "Taken@example.com"})
    await service.update(customer.id, {"email": "New.Address@example.com"})
    assert customer.email == "new.address@example.com"
    assert await world.auth_service().login_customer(
        "new.address@example.com", PASSWORD, client_ip=IP
    )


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
    first = await world.active_customer("first@example.com")
    second = await world.active_customer("second@example.com")
    phone = await service.add_phone(first.id, "+923001234567")

    with pytest.raises(ConflictError):
        await service.add_phone(second.id, "+92 300 1234567")

    await service.deactivate_phone(first.id, phone.id)
    assert await service.add_phone(second.id, "+923001234567")


async def test_phone_operations_are_scoped_to_the_customer(world: World) -> None:
    service = world.customer_admin_service()
    first = await world.active_customer("first@example.com")
    second = await world.active_customer("second@example.com")
    phone = await service.add_phone(first.id, "+923001234567")
    with pytest.raises(NotFoundError):
        await service.deactivate_phone(second.id, phone.id)
