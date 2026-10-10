"""Admin panel authentication. Separate from customer auth (FR-AUTH-7)."""

from fastapi import APIRouter, Depends, status

from app.api.deps import get_auth_service, get_client_ip, get_current_admin
from app.modules.auth.schemas import AdminLoginIn, AdminMeOut, RefreshIn, TokenPairOut
from app.modules.auth.service import AdminPrincipal, AuthService

router = APIRouter(tags=["admin auth"])


@router.post("/auth/login")
async def login(
    body: AdminLoginIn,
    auth: AuthService = Depends(get_auth_service),
    client_ip: str = Depends(get_client_ip),
) -> TokenPairOut:
    return TokenPairOut.from_issued(
        await auth.login_admin(body.email, body.password, client_ip=client_ip)
    )


@router.post("/auth/refresh")
async def refresh(body: RefreshIn, auth: AuthService = Depends(get_auth_service)) -> TokenPairOut:
    return TokenPairOut.from_issued(await auth.refresh(body.refresh_token, kind="admin"))


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    principal: AdminPrincipal = Depends(get_current_admin),
    auth: AuthService = Depends(get_auth_service),
) -> None:
    await auth.logout(principal.family_id)


@router.get("/me")
async def me(
    principal: AdminPrincipal = Depends(get_current_admin),
    auth: AuthService = Depends(get_auth_service),
) -> AdminMeOut:
    return AdminMeOut.model_validate(await auth.get_admin_profile(principal.admin_id))
