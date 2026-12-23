from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_guest
from app.models import ExperienceCode, Guest
from app.schemas.booking import (
    AvailabilityResponse,
    BookingLockRequest,
    BookingLockResponse,
)
from app.services import seat_lock_service

router = APIRouter(tags=["bookings"])


@router.get("/availability", response_model=AvailabilityResponse)
async def get_availability_endpoint(
    trip_date: Annotated[date, Query(description="Trip date in YYYY-MM-DD format")],
    experience_code: Annotated[ExperienceCode, Query(description="Experience code")],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AvailabilityResponse:
    """Return aggregated vehicle seat maps, remaining seats, and pricing for a date."""
    return await seat_lock_service.get_availability(
        db=db,
        trip_date=trip_date,
        experience_code=experience_code,
    )


@router.post(
    "/bookings/lock",
    response_model=BookingLockResponse,
    status_code=status.HTTP_201_CREATED,
)
async def lock_seats_endpoint(
    payload: BookingLockRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_guest: Annotated[Guest, Depends(get_current_guest)],
) -> BookingLockResponse:
    """Atomically lock selected seats for 10 minutes for an authenticated guest."""
    return await seat_lock_service.lock_seats(
        db=db,
        guest=current_guest,
        payload=payload,
    )
