from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_optional_admin
from app.models import (
    Admin,
    Booking,
    BookingSeat,
    BookingStatus,
    Experience,
    ExperienceCode,
    TripSchedule,
    Vehicle,
)
from app.schemas.booking import (
    AvailabilityResponse,
    BookingLockRequest,
    BookingLockResponse,
    BookingLookupResponse,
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
) -> BookingLockResponse:
    """Publicly lock selected seats for 10 minutes with direct contact & pax info."""
    return await seat_lock_service.lock_seats(db=db, payload=payload)


@router.get("/bookings/lookup", response_model=BookingLookupResponse)
async def lookup_booking_endpoint(
    booking_ref: Annotated[str, Query(min_length=3)],
    contact: Annotated[str, Query(min_length=3, description="Guest email or 10-digit phone")],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> BookingLookupResponse:
    """Look up a booking by booking_ref and matching guest email or phone."""
    cleaned_ref = booking_ref.strip().upper()
    cleaned_contact = contact.strip()

    row = (
        await db.execute(
            select(Booking, TripSchedule, Experience, Vehicle)
            .join(TripSchedule, Booking.schedule_id == TripSchedule.id)
            .join(Experience, TripSchedule.experience_id == Experience.id)
            .join(Vehicle, TripSchedule.vehicle_id == Vehicle.id)
            .where(
                Booking.booking_ref == cleaned_ref,
                or_(
                    Booking.guest_email.ilike(cleaned_contact),
                    Booking.guest_phone == cleaned_contact,
                ),
            )
        )
    ).one_or_none()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No booking found matching that reference and email/phone.",
        )

    booking, schedule, exp, vehicle = row
    seat_nums = list(
        (
            await db.execute(
                select(BookingSeat.seat_number).where(BookingSeat.booking_id == booking.id)
            )
        ).scalars().all()
    )

    return BookingLookupResponse(
        booking_id=booking.id,
        booking_ref=booking.booking_ref,
        ticket_token=booking.ticket_token,
        trip_date=schedule.trip_date,
        experience_code=exp.code,
        experience_title=exp.title,
        vehicle_name=vehicle.name,
        registration_no=vehicle.registration_no,
        guest_name=booking.guest_name,
        guest_age=booking.guest_age,
        guest_email=booking.guest_email,
        guest_phone=booking.guest_phone,
        pax_count=booking.pax_count,
        seat_count=booking.seat_count,
        seat_numbers=seat_nums,
        base_amount=booking.base_amount,
        gst_amount=booking.gst_amount,
        total_amount=booking.total_amount,
        status=booking.status,
        created_at=booking.created_at,
    )


@router.get("/bookings/{booking_ref}/ticket")
async def download_ticket_pdf_endpoint(
    booking_ref: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    token: Annotated[UUID | None, Query()] = None,
    current_admin: Annotated[Admin | None, Depends(get_optional_admin)] = None,
) -> Response:
    """Download a PDF boarding pass using ?token=<ticket_token> OR an Admin Bearer token."""
    row = (
        await db.execute(
            select(Booking, TripSchedule, Experience, Vehicle)
            .join(TripSchedule, Booking.schedule_id == TripSchedule.id)
            .join(Experience, TripSchedule.experience_id == Experience.id)
            .join(Vehicle, TripSchedule.vehicle_id == Vehicle.id)
            .where(Booking.booking_ref == booking_ref.strip().upper())
        )
    ).one_or_none()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found.",
        )

    booking, schedule, exp, vehicle = row

    is_admin = current_admin is not None
    is_valid_token = token is not None and booking.ticket_token == token
    if not is_admin and not is_valid_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Valid ticket_token or Admin authentication is required.",
        )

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
        guest_name=booking.guest_name,
        guest_age=booking.guest_age,
        guest_email=booking.guest_email,
        guest_phone=booking.guest_phone,
        pax_count=booking.pax_count,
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
