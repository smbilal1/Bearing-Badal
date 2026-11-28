from fastapi import APIRouter

from app.api.v1.admin import (
    app_config,
    auth,
    catalog,
    customers,
    imports,
    overview,
    quotes,
    suppliers,
)

router = APIRouter(prefix="/admin")
router.include_router(auth.router)
router.include_router(customers.router)
router.include_router(app_config.router)
router.include_router(catalog.router)
router.include_router(suppliers.router)
router.include_router(imports.router)
router.include_router(quotes.router)
router.include_router(overview.router)
