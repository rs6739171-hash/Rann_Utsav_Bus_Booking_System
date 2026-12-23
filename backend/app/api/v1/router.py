from fastapi import APIRouter

from app.api.v1.admin_auth import router as admin_auth_router
from app.api.v1.admin_fleet import router as admin_fleet_router
from app.api.v1.admin_ops import router as admin_ops_router
from app.api.v1.bookings import router as bookings_router
from app.api.v1.guest_auth import router as guest_auth_router
from app.api.v1.payments import router as payments_router
from app.core.config import get_settings

api_router = APIRouter()
api_router.include_router(guest_auth_router)
api_router.include_router(admin_auth_router)
api_router.include_router(admin_fleet_router)
api_router.include_router(admin_ops_router)
api_router.include_router(bookings_router)
api_router.include_router(payments_router)


@api_router.get("/meta", tags=["meta"])
async def get_platform_meta() -> dict[str, str]:
    """Return platform metadata and active booking season end date."""
    settings = get_settings()
    return {
        "platform": settings.APP_NAME,
        "booking_end_date": settings.BOOKING_END_DATE.isoformat(),
    }
