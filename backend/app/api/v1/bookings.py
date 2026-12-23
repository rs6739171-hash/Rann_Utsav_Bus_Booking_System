from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_guest
from app.models import (
    Booking,
    BookingSeat,
    BookingStatus,
    Experience,
    ExperienceCode,
    Guest,
    TripSchedule,
    Vehicle,
)
from app.schemas.booking import (
    AvailabilityResponse,
    BookingLockRequest,
    BookingLockResponse,
    GuestBookingItem,
)
from app.services import seat_lock_service
from app.services.ticket_service import generate_ticket_pdf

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


@router.get("/bookings/me", response_model=list[GuestBookingItem])
async def list_my_bookings_endpoint(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_guest: Annotated[Guest, Depends(get_current_guest)],
) -> list[GuestBookingItem]:
    """List bookings for the authenticated guest (newest first)."""
    rows = (
        await db.execute(
            select(Booking, TripSchedule, Experience, Vehicle)
            .join(TripSchedule, Booking.schedule_id == TripSchedule.id)
            .join(Experience, TripSchedule.experience_id == Experience.id)
            .join(Vehicle, TripSchedule.vehicle_id == Vehicle.id)
            .where(Booking.guest_id == current_guest.id)
            .order_by(Booking.created_at.desc())
        )
    ).all()

    items: list[GuestBookingItem] = []
    for booking, schedule, exp, vehicle in rows:
        seat_nums = list(
            (
                await db.execute(
                    select(BookingSeat.seat_number).where(
                        BookingSeat.booking_id == booking.id
                    )
                )
            ).scalars().all()
        )
        items.append(
            GuestBookingItem(
                booking_id=booking.id,
                booking_ref=booking.booking_ref,
                trip_date=schedule.trip_date,
                experience_code=exp.code,
                experience_title=exp.title,
                vehicle_name=vehicle.name,
                registration_no=vehicle.registration_no,
                seat_count=booking.seat_count,
                seat_numbers=seat_nums,
                base_amount=booking.base_amount,
                gst_amount=booking.gst_amount,
                total_amount=booking.total_amount,
                status=booking.status,
                created_at=booking.created_at,
            )
        )
    return items


@router.get("/bookings/{booking_ref}/ticket")
async def download_ticket_pdf_endpoint(
    booking_ref: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_guest: Annotated[Guest, Depends(get_current_guest)],
) -> Response:
    """Download a PDF boarding pass for a confirmed guest booking."""
    row = (
        await db.execute(
            select(Booking, TripSchedule, Experience, Vehicle)
            .join(TripSchedule, Booking.schedule_id == TripSchedule.id)
            .join(Experience, TripSchedule.experience_id == Experience.id)
            .join(Vehicle, TripSchedule.vehicle_id == Vehicle.id)
            .where(
                Booking.booking_ref == booking_ref,
                Booking.guest_id == current_guest.id,
            )
        )
    ).one_or_none()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found.",
        )

    booking, schedule, exp, vehicle = row
    if booking.status != BookingStatus.CONFIRMED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ticket PDF is only available for confirmed bookings.",
        )

    seat_nums = list(
        (
            await db.execute(
                select(BookingSeat.seat_number).where(BookingSeat.booking_id == booking.id)
            )
        ).scalars().all()
    )

    pdf_bytes = generate_ticket_pdf(
        booking_ref=booking.booking_ref,
        guest_name=current_guest.full_name,
        guest_phone=current_guest.phone,
        room_number=booking.room_number_snapshot,
        experience_title=exp.title,
        trip_date=schedule.trip_date.isoformat(),
        reporting_time=exp.reporting_time,
        departure_time=exp.departure_time,
        vehicle_name=vehicle.name,
        registration_no=vehicle.registration_no,
        seats=seat_nums,
        total_amount=f"{booking.total_amount:.2f}",
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{booking.booking_ref}-ticket.pdf"'
        },
    )
