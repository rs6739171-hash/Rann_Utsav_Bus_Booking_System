from fastapi import APIRouter

from app.core.config import get_settings

api_router = APIRouter()


@api_router.get("/meta", tags=["meta"])
async def get_platform_meta() -> dict[str, str]:
    """Return platform metadata and active booking season end date."""
    settings = get_settings()
    return {
        "platform": settings.APP_NAME,
        "booking_end_date": settings.BOOKING_END_DATE.isoformat(),
    }
