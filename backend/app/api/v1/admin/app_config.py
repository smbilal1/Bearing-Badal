from fastapi import APIRouter, Depends

from app.api.deps import get_app_config_service, get_current_admin, require_admin_role
from app.modules.app_config.schemas import AppConfigOut, MinMobileVersionIn
from app.modules.app_config.service import AppConfigService
from app.modules.auth.service import AdminPrincipal

router = APIRouter(prefix="/app-config", tags=["admin app config"])


@router.get("")
async def get_app_config(
    _: AdminPrincipal = Depends(get_current_admin),
    config: AppConfigService = Depends(get_app_config_service),
) -> AppConfigOut:
    return AppConfigOut(min_mobile_version=await config.min_mobile_version())


@router.put("")
async def set_app_config(
    body: MinMobileVersionIn,
    _: AdminPrincipal = Depends(require_admin_role),
    config: AppConfigService = Depends(get_app_config_service),
) -> AppConfigOut:
    """Apps below this version are told to update before they can be used (NFR-10)."""
    version = await config.set_min_mobile_version(body.min_mobile_version)
    return AppConfigOut(min_mobile_version=version)
