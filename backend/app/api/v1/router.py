"""Versioned API (NFR-B7), split by audience (REQUIREMENTS.md §9):
/api/v1/customer, /api/v1/admin; /api/v1/public (later) and /api/v1/webhooks (B5).
"""

from fastapi import APIRouter

from app.api.v1.admin.router import router as admin_router
from app.api.v1.customer.router import router as customer_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(customer_router)
api_router.include_router(admin_router)
