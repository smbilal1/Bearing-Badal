from fastapi import APIRouter

from app.api.v1.customer import auth, availability, catalog, profile, quotes

router = APIRouter(prefix="/customer")
router.include_router(auth.router)
router.include_router(profile.router)
router.include_router(catalog.router)
router.include_router(availability.router)
router.include_router(quotes.router)
