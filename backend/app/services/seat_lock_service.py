import secrets
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import (
    Booking,
    BookingSeat,
    BookingStatus,
    Experience,
    ExperienceCode,
    SeatStatus,
    TripSchedule,
    TripStatus,
    Vehicle,
)
from app.schemas.booking import (
    AvailabilityResponse,
    BookingLockRequest,
    BookingLockResponse,
    BookingSeatSummary,
    PricingInfo,
    SeatMapItem,
    VehicleScheduleAvailability,
)
from app.services.razorpay_service import create_order_for_booking

LOCK_DURATION_MINUTES = 10
SOLD_OUT_MESSAGE = (
    "No seats available for the given date. "
    "You can book for another available date valid till 28th Feb."
)


def _generate_booking_ref(trip_date: date) -> str:
    suffix = secrets.token_hex(2).upper()
    return f"LJS-{trip_date.strftime('%Y%m%d')}-{suffix}"


def _calculate_pricing(base_price: Decimal, gst_percent: Decimal) -> PricingInfo:
    gst_amount = (base_price * gst_percent / Decimal(100)).quantize(Decimal("0.01"))
    return PricingInfo(
        base_price=base_price,
        gst_percent=gst_percent,
        gst_amount=gst_amount,
        total_per_seat=base_price + gst_amount,
    )


async def get_availability(
    db: AsyncSession,
    trip_date: date,
    experience_code: ExperienceCode,
) -> AvailabilityResponse:
    """Aggregate active schedules, seat maps, pricing, and next open dates."""
    settings = get_settings()
    today = date.today()
    if trip_date < today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected trip_date cannot be in the past.",
        )
    if trip_date > settings.BOOKING_END_DATE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Bookings are only available through {settings.BOOKING_END_DATE.isoformat()}."
            ),
        )

    experience = (
        await db.execute(select(Experience).where(Experience.code == experience_code))
    ).scalar_one_or_none()
    if experience is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Experience not found.",
        )

    pricing = _calculate_pricing(experience.base_price, experience.gst_percent)

    rows = (
        await db.execute(
            select(TripSchedule, Vehicle)
            .join(Vehicle, TripSchedule.vehicle_id == Vehicle.id)
            .where(
                TripSchedule.trip_date == trip_date,
                TripSchedule.experience_id == experience.id,
                TripSchedule.status != TripStatus.CANCELLED,
                Vehicle.is_active.is_(True),
            )
            .order_by(TripSchedule.id.asc())
        )
    ).all()

    schedule_items: list[VehicleScheduleAvailability] = []
    total_remaining = 0

    for schedule, vehicle in rows:
        taken_seats = (
            await db.execute(
                select(BookingSeat).where(
                    BookingSeat.schedule_id == schedule.id,
                    BookingSeat.status.in_([SeatStatus.LOCKED, SeatStatus.CONFIRMED]),
                )
            )
        ).scalars().all()
        status_by_seat = {bs.seat_number: bs.status for bs in taken_seats}

        seat_map: list[SeatMapItem] = []
        remaining = 0
        for seat_no in vehicle.seat_numbers:
            seat_status = status_by_seat.get(seat_no)
            if seat_status == SeatStatus.CONFIRMED:
                mapped = "BOOKED"
            elif seat_status == SeatStatus.LOCKED:
                mapped = "LOCKED"
            else:
                mapped = "AVAILABLE"
                remaining += 1
            seat_map.append(SeatMapItem(seat_number=seat_no, status=mapped))

        total_remaining += remaining
        schedule_items.append(
            VehicleScheduleAvailability(
                schedule_id=schedule.id,
                vehicle_id=vehicle.id,
                vehicle_name=vehicle.name,
                vehicle_type=vehicle.vehicle_type,
                custom_type_label=vehicle.custom_type_label,
                registration_no=vehicle.registration_no,
                total_seats=vehicle.total_seats,
                remaining_seats=remaining,
                layout_config=vehicle.layout_config,
                seat_map=seat_map,
            )
        )

    if total_remaining == 0:
        upcoming_dates = list(
            (
                await db.execute(
                    select(TripSchedule.trip_date)
                    .join(Vehicle, TripSchedule.vehicle_id == Vehicle.id)
                    .where(
                        TripSchedule.experience_id == experience.id,
                        TripSchedule.trip_date > trip_date,
                        TripSchedule.trip_date <= settings.BOOKING_END_DATE,
                        TripSchedule.status == TripStatus.OPEN,
                        Vehicle.is_active.is_(True),
                        TripSchedule.booked_count < Vehicle.total_seats,
                    )
                    .distinct()
                    .order_by(TripSchedule.trip_date.asc())
                    .limit(5)
                )
            ).scalars().all()
        )
        return AvailabilityResponse(
            trip_date=trip_date,
            experience_code=experience.code,
            experience_title=experience.title,
            status="SOLD_OUT",
            message=SOLD_OUT_MESSAGE,
            total_remaining_seats=0,
            pricing=pricing,
            schedules=schedule_items,
            next_available_dates=upcoming_dates,
        )

    return AvailabilityResponse(
        trip_date=trip_date,
        experience_code=experience.code,
        experience_title=experience.title,
        status="AVAILABLE",
        total_remaining_seats=total_remaining,
        pricing=pricing,
        schedules=schedule_items,
        next_available_dates=[],
    )


async def lock_seats(
    db: AsyncSession,
    payload: BookingLockRequest,
) -> BookingLockResponse:
    """Atomically lock selected seats for 10 minutes inside a PostgreSQL transaction."""
    if not payload.non_refundable_accepted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="non_refundable_accepted must be True to lock seats.",
        )

    cleaned_seats = [s.strip() for s in payload.selected_seats]
    if any(not s for s in cleaned_seats) or len(set(cleaned_seats)) != len(cleaned_seats):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="selected_seats must be non-empty and unique.",
        )
    if len(cleaned_seats) != payload.pax_count:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Number of selected_seats must equal pax_count.",
        )

    guest_name = payload.guest_name.strip()
    if not guest_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="guest_name is required.",
        )
    guest_email = str(payload.guest_email).strip().lower()
    guest_phone = payload.guest_phone.strip()

    settings = get_settings()

    schedule = (
        await db.execute(
            select(TripSchedule)
            .where(TripSchedule.id == payload.schedule_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if schedule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip schedule not found.",
        )
    if schedule.status != TripStatus.OPEN:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This trip schedule is not open for booking.",
        )
    if schedule.trip_date < date.today() or schedule.trip_date > settings.BOOKING_END_DATE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Trip date is outside the active booking window.",
        )

    vehicle = (
        await db.execute(select(Vehicle).where(Vehicle.id == schedule.vehicle_id))
    ).scalar_one_or_none()
    if vehicle is None or not vehicle.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assigned vehicle is inactive or unavailable.",
        )

    valid_seat_set = set(vehicle.seat_numbers)
    invalid_seats = [s for s in cleaned_seats if s not in valid_seat_set]
    if invalid_seats:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid seat numbers for this vehicle: {', '.join(invalid_seats)}",
        )

    experience = (
        await db.execute(select(Experience).where(Experience.id == schedule.experience_id))
    ).scalar_one()

    taken_seats = list(
        (
            await db.execute(
                select(BookingSeat.seat_number).where(
                    BookingSeat.schedule_id == schedule.id,
                    BookingSeat.seat_number.in_(cleaned_seats),
                    BookingSeat.status.in_([SeatStatus.LOCKED, SeatStatus.CONFIRMED]),
                )
            )
        ).scalars().all()
    )
    if taken_seats:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Seats already locked or booked: {', '.join(taken_seats)}",
        )

    seat_count = len(cleaned_seats)
    base_amount = (experience.base_price * seat_count).quantize(Decimal("0.01"))
    gst_amount = (base_amount * experience.gst_percent / Decimal(100)).quantize(
        Decimal("0.01")
    )
    total_amount = base_amount + gst_amount
    lock_expires_at = datetime.now(UTC) + timedelta(minutes=LOCK_DURATION_MINUTES)

    booking = Booking(
        booking_ref=_generate_booking_ref(schedule.trip_date),
        guest_name=guest_name,
        guest_age=payload.guest_age,
        guest_email=guest_email,
        guest_phone=guest_phone,
        pax_count=payload.pax_count,
        ticket_token=uuid.uuid4(),
        schedule_id=schedule.id,
        seat_count=seat_count,
        base_amount=base_amount,
        gst_amount=gst_amount,
        total_amount=total_amount,
        non_refundable_accepted=True,
        status=BookingStatus.PENDING_PAYMENT,
        lock_expires_at=lock_expires_at,
    )
    db.add(booking)
    await db.flush()

    seat_rows: list[BookingSeat] = []
    for seat_no in cleaned_seats:
        bs = BookingSeat(
            schedule_id=schedule.id,
            booking_id=booking.id,
            seat_number=seat_no,
            passenger_name=guest_name,
            status=SeatStatus.LOCKED,
        )
        db.add(bs)
        seat_rows.append(bs)

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="One or more selected seats were just locked by another guest.",
        ) from exc

    await db.refresh(booking)

    payment, amount_paise = await create_order_for_booking(db=db, booking=booking)

    return BookingLockResponse(
        booking_id=booking.id,
        booking_ref=booking.booking_ref,
        ticket_token=booking.ticket_token,
        razorpay_order_id=payment.razorpay_order_id,
        razorpay_key_id=settings.RAZORPAY_KEY_ID,
        amount_paise=amount_paise,
        schedule_id=schedule.id,
        trip_date=schedule.trip_date,
        experience_code=experience.code,
        experience_title=experience.title,
        guest_name=booking.guest_name,
        guest_age=booking.guest_age,
        guest_email=booking.guest_email,
        guest_phone=booking.guest_phone,
        pax_count=booking.pax_count,
        seat_count=booking.seat_count,
        base_amount=booking.base_amount,
        gst_amount=booking.gst_amount,
        total_amount=booking.total_amount,
        status=booking.status,
        lock_expires_at=lock_expires_at,
        seats=[
            BookingSeatSummary(
                seat_number=bs.seat_number,
                passenger_name=bs.passenger_name,
                status=bs.status,
            )
            for bs in seat_rows
        ],
    )
