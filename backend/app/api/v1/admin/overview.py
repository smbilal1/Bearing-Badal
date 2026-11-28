"""The admin portal's overview page in one request (added 2026-11-26). Staff can view it."""

from fastapi import APIRouter, Depends

from app.api.deps import get_admin_overview_service, get_current_admin
from app.modules.auth.service import AdminPrincipal
from app.modules.overview.schemas import OverviewAdminOut
from app.modules.overview.service import AdminOverviewService

router = APIRouter(prefix="/overview", tags=["admin overview"])


@router.get("")
async def get_overview(
    _: AdminPrincipal = Depends(get_current_admin),
    service: AdminOverviewService = Depends(get_admin_overview_service),
) -> OverviewAdminOut:
    """Counts for the tiles (each matches the list it links to), the latest quote requests and
    the accounts awaiting approval."""
    return OverviewAdminOut.from_overview(await service.overview())
