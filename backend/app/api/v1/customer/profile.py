from fastapi import APIRouter, Depends

from app.api.deps import get_app_config_service, get_current_customer, get_customer_service
from app.modules.app_config.schemas import AppConfigOut
from app.modules.app_config.service import AppConfigService
from app.modules.auth.service import CustomerPrincipal
from app.modules.customers.schemas import CustomerMeOut
from app.modules.customers.service import CustomerService

router = APIRouter(tags=["customer"])


@router.get("/me")
async def me(
    principal: CustomerPrincipal = Depends(get_current_customer),
    customers: CustomerService = Depends(get_customer_service),
) -> CustomerMeOut:
    return CustomerMeOut.model_validate(await customers.get_profile(principal.customer_id))


@router.get("/app-config")
async def app_config(config: AppConfigService = Depends(get_app_config_service)) -> AppConfigOut:
    """No login needed: the app checks this before showing the login screen (NFR-10)."""
    return AppConfigOut(min_mobile_version=await config.min_mobile_version())
