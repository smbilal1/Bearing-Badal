"""Customer authentication for the mobile app (FR-AUTH-1..6) and self sign-up.

Sign-up: POST /signup (email, phone, password) emails a 6-digit code; POST /verify-email
(email, code, password) creates the account, starts the 5-day trial and logs the user in.
After the trial, only accounts an admin has approved can log in.
"""

from fastapi import APIRouter, Depends, status

from app.api.deps import (
    get_auth_service,
    get_client_ip,
    get_current_customer,
    get_email_kicker,
    get_signup_service,
)
from app.email_dispatch import EmailKicker
from app.modules.auth.schemas import (
    CustomerLoginIn,
    RefreshIn,
    ResendCodeIn,
    SetPasswordIn,
    SignupAcceptedOut,
    SignupIn,
    TokenPairOut,
    VerifyEmailIn,
)
from app.modules.auth.service import AuthService, CustomerPrincipal
from app.modules.auth.signup import SignupService

router = APIRouter(prefix="/auth", tags=["customer auth"])


@router.post("/signup", status_code=status.HTTP_202_ACCEPTED)
async def signup(
    body: SignupIn,
    signups: SignupService = Depends(get_signup_service),
    client_ip: str = Depends(get_client_ip),
    emails: EmailKicker = Depends(get_email_kicker),
) -> SignupAcceptedOut:
    """Emails a 6-digit verification code. The answer is the same whether or not the email
    already has an account (an existing account gets no code), so it cannot be used to find
    out who is registered. Signing up again before verifying replaces the details and sends
    a new code (at most once a minute)."""
    await signups.signup(
        email=body.email, phone=body.phone, password=body.password, client_ip=client_ip
    )
    emails.kick()  # in the background, also when no code was queued: timing reveals nothing
    return SignupAcceptedOut(code_expires_in_seconds=signups.code_ttl_seconds)


@router.post("/verify-email")
async def verify_email(
    body: VerifyEmailIn, signups: SignupService = Depends(get_signup_service)
) -> TokenPairOut:
    """Send the code from the email and the same password as at sign-up. Creates the account,
    starts the free trial and returns a session (the user is logged in). A wrong or expired
    code is 401 `invalid_code`; after 5 wrong tries the code stops working: request a new one.
    """
    issued = await signups.verify(email=body.email, code=body.code, password=body.password)
    return TokenPairOut.from_issued(issued)


@router.post("/resend-code", status_code=status.HTTP_202_ACCEPTED)
async def resend_code(
    body: ResendCodeIn,
    signups: SignupService = Depends(get_signup_service),
    client_ip: str = Depends(get_client_ip),
    emails: EmailKicker = Depends(get_email_kicker),
) -> SignupAcceptedOut:
    """A new code for a sign-up that is not verified yet (at most once a minute). Same answer
    whether or not such a sign-up exists."""
    await signups.resend(email=body.email, client_ip=client_ip)
    emails.kick()
    return SignupAcceptedOut(code_expires_in_seconds=signups.code_ttl_seconds)


@router.post("/login")
async def login(
    body: CustomerLoginIn,
    auth: AuthService = Depends(get_auth_service),
    client_ip: str = Depends(get_client_ip),
) -> TokenPairOut:
    """403 `trial_expired`: the trial ended and an admin has not approved the account yet.
    403 `account_disabled`: deactivated by an admin."""
    issued = await auth.login_customer(body.email, body.password, client_ip=client_ip)
    return TokenPairOut.from_issued(issued)


@router.post("/set-password")
async def set_password(
    body: SetPasswordIn,
    auth: AuthService = Depends(get_auth_service),
    client_ip: str = Depends(get_client_ip),
) -> TokenPairOut:
    """For customers created by an admin (or after an admin reset): use the one-time setup
    code to choose a password. Returns a session, so the customer is logged in straight away."""
    issued = await auth.set_customer_password(
        body.email, body.setup_code, body.new_password, client_ip=client_ip
    )
    return TokenPairOut.from_issued(issued)


@router.post("/refresh")
async def refresh(body: RefreshIn, auth: AuthService = Depends(get_auth_service)) -> TokenPairOut:
    """Rotates the refresh token: the old one stops working. Clients must not refresh twice in
    parallel with the same token (a second attempt is refused). Refused once the account loses
    access (trial ended without approval, or deactivated)."""
    return TokenPairOut.from_issued(await auth.refresh(body.refresh_token, kind="customer"))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    principal: CustomerPrincipal = Depends(get_current_customer),
    auth: AuthService = Depends(get_auth_service),
) -> None:
    await auth.logout(principal.family_id)
