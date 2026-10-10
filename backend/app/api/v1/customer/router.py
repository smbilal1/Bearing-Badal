from fastapi import APIRouter

from app.api.v1.customer import auth, profile

router = APIRouter(prefix="/customer")
router.include_router(auth.router)
router.include_router(profile.router)
