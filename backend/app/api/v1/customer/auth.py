"""Customer authentication for the mobile app (FR-AUTH-1..6). There is no sign-up endpoint."""

from fastapi import APIRouter, Depends, status

from app.api.deps import get_auth_service, get_client_ip, get_current_customer
from app.modules.auth.schemas import CustomerLoginIn, RefreshIn, SetPasswordIn, TokenPairOut
from app.modules.auth.service import AuthService, CustomerPrincipal

router = APIRouter(prefix="/auth", tags=["customer auth"])


@router.post("/login")
async def login(
    body: CustomerLoginIn,
    auth: AuthService = Depends(get_auth_service),
    client_ip: str = Depends(get_client_ip),
) -> TokenPairOut:
    issued = await auth.login_customer(
        body.username, body.password, client_ip=client_ip, device_label=body.device_label
    )
    return TokenPairOut.from_issued(issued)


@router.post("/set-password")
async def set_password(
    body: SetPasswordIn,
    auth: AuthService = Depends(get_auth_service),
    client_ip: str = Depends(get_client_ip),
) -> TokenPairOut:
    """First login, or after an admin reset: use the one-time setup code to choose a password.
    Returns a session, so the customer is logged in straight away."""
    issued = await auth.set_customer_password(
        body.username,
        body.setup_code,
        body.new_password,
        client_ip=client_ip,
        device_label=body.device_label,
    )
    return TokenPairOut.from_issued(issued)


@router.post("/refresh")
async def refresh(body: RefreshIn, auth: AuthService = Depends(get_auth_service)) -> TokenPairOut:
    """Rotates the refresh token: the old one stops working. Clients must not refresh twice in
    parallel with the same token (a second attempt is refused)."""
    return TokenPairOut.from_issued(await auth.refresh(body.refresh_token, kind="customer"))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    principal: CustomerPrincipal = Depends(get_current_customer),
    auth: AuthService = Depends(get_auth_service),
) -> None:
    await auth.logout(principal.family_id)
