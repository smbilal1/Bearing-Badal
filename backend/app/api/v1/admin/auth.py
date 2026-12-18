"""Admin panel authentication. Separate from customer auth (FR-AUTH-7).

Forgot password: POST /auth/forgot-password emails a one-time link to the portal's reset page;
POST /auth/reset-password sets the new password from that link. Signed-in admins change their
password with POST /auth/change-password (needs the current password).
"""

from fastapi import APIRouter, Depends, status

from app.api.deps import (
    get_admin_password_reset_service,
    get_auth_service,
    get_client_ip,
    get_current_admin,
    get_email_kicker,
)
from app.email_dispatch import EmailKicker
from app.modules.auth.admin_reset import AdminPasswordResetService
from app.modules.auth.schemas import (
    AdminChangePasswordIn,
    AdminForgotPasswordIn,
    AdminForgotPasswordOut,
    AdminLoginIn,
    AdminMeOut,
    AdminResetPasswordIn,
    RefreshIn,
    TokenPairOut,
)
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


@router.post("/auth/forgot-password", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(
    body: AdminForgotPasswordIn,
    resets: AdminPasswordResetService = Depends(get_admin_password_reset_service),
    client_ip: str = Depends(get_client_ip),
    emails: EmailKicker = Depends(get_email_kicker),
) -> AdminForgotPasswordOut:
    """Emails a one-time link (valid 30 minutes) to reset the password. The answer is the same
    whether or not the email belongs to an admin."""
    await resets.request_reset(email=body.email, client_ip=client_ip)
    emails.kick()  # in the background, also when nothing was queued: timing reveals nothing
    return AdminForgotPasswordOut()


@router.post("/auth/reset-password", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(
    body: AdminResetPasswordIn,
    resets: AdminPasswordResetService = Depends(get_admin_password_reset_service),
) -> None:
    """Sets the new password from the emailed link and signs the admin out everywhere. A used,
    expired or unknown link is 422 `invalid_reset_link`."""
    await resets.reset_password(token=body.token, new_password=body.new_password)


@router.post("/auth/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    body: AdminChangePasswordIn,
    principal: AdminPrincipal = Depends(get_current_admin),
    auth: AuthService = Depends(get_auth_service),
    client_ip: str = Depends(get_client_ip),
) -> None:
    """Needs the current password (422 `wrong_password` if it is wrong; wrong tries count
    toward the login lockout). Signs out the admin's other devices; this one stays signed in."""
    await auth.change_admin_password(
        principal,
        current_password=body.current_password,
        new_password=body.new_password,
        client_ip=client_ip,
    )


@router.get("/me")
async def me(
    principal: AdminPrincipal = Depends(get_current_admin),
    auth: AuthService = Depends(get_auth_service),
) -> AdminMeOut:
    return AdminMeOut.model_validate(await auth.get_admin_profile(principal.admin_id))
