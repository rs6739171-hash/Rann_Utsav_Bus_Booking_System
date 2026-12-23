import hashlib
import hmac
import secrets
from decimal import Decimal
from typing import Any

import razorpay
from fastapi import HTTPException, status
from razorpay.errors import BadRequestError, GatewayError, ServerError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import (
    Booking,
    BookingSeat,
    BookingStatus,
    Payment,
    PaymentStatus,
    SeatStatus,
    TripSchedule,
    TripStatus,
    Vehicle,
)


def get_razorpay_client() -> razorpay.Client:
    """Return configured Razorpay API client."""
    settings = get_settings()
    return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


def to_paise(amount_inr: Decimal) -> int:
    """Convert an INR Decimal amount to integer paise."""
    return int((amount_inr * Decimal(100)).quantize(Decimal(1)))


def _is_demo_razorpay_mode() -> bool:
    settings = get_settings()
    return settings.APP_ENV.lower() != "production" and (
        settings.RAZORPAY_KEY_ID.startswith("CHANGE_ME")
        or settings.RAZORPAY_KEY_ID.startswith("rzp_test_replace")
    )


def verify_razorpay_signature(
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
) -> bool:
    """Verify Razorpay checkout payment signature using HMAC-SHA256."""
    if _is_demo_razorpay_mode() and razorpay_order_id.startswith("order_demo_"):
        return razorpay_signature == "demo_signature"
    settings = get_settings()
    message = f"{razorpay_order_id}|{razorpay_payment_id}".encode()
    expected = hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, razorpay_signature)


def verify_webhook_signature(raw_body: bytes, signature: str) -> bool:
    """Verify Razorpay webhook X-Razorpay-Signature header using HMAC-SHA256."""
    settings = get_settings()
    expected = hmac.new(
        settings.RAZORPAY_WEBHOOK_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


async def create_order_for_booking(
    db: AsyncSession,
    booking: Booking,
) -> tuple[Payment, int]:
    """Create a Razorpay Order in paise and persist a CREATED payment row."""
    amount_paise = to_paise(booking.total_amount)
    if _is_demo_razorpay_mode():
        order_id = f"order_demo_{secrets.token_hex(6)}"
    else:
        client = get_razorpay_client()
        try:
            order = client.order.create(
                {
                    "amount": amount_paise,
                    "currency": "INR",
                    "receipt": booking.booking_ref,
                    "notes": {
                        "booking_id": str(booking.id),
                        "booking_ref": booking.booking_ref,
                    },
                }
            )
            order_id = order["id"]
        except (BadRequestError, GatewayError, ServerError) as exc:
            booking.status = BookingStatus.EXPIRED
            seat_rows = (
                await db.execute(select(BookingSeat).where(BookingSeat.booking_id == booking.id))
            ).scalars().all()
            for seat in seat_rows:
                if seat.status == SeatStatus.LOCKED:
                    seat.status = SeatStatus.RELEASED
            await db.commit()
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Razorpay order creation failed: {exc}",
            ) from exc

    payment = Payment(
        booking_id=booking.id,
        razorpay_order_id=order_id,
        amount=booking.total_amount,
        status=PaymentStatus.CREATED,
    )
    db.add(payment)
    await db.commit()
    await db.refresh(payment)
    return payment, amount_paise


async def confirm_booking_payment(
    db: AsyncSession,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str | None = None,
    method: str | None = None,
    raw_webhook_payload: dict[str, Any] | None = None,
) -> tuple[Payment, Booking]:
    """Idempotently mark payment CAPTURED, confirm booking/seats, and update booked_count."""
    payment = (
        await db.execute(
            select(Payment).where(Payment.razorpay_order_id == razorpay_order_id)
        )
    ).scalar_one_or_none()
    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment order not found.",
        )

    booking = (
        await db.execute(select(Booking).where(Booking.id == payment.booking_id))
    ).scalar_one_or_none()
    if booking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found.",
        )

    if (
        payment.status == PaymentStatus.CAPTURED
        and booking.status == BookingStatus.CONFIRMED
    ):
        return payment, booking

    payment.status = PaymentStatus.CAPTURED
    payment.razorpay_payment_id = razorpay_payment_id
    if razorpay_signature is not None:
        payment.razorpay_signature = razorpay_signature
    if method is not None:
        payment.method = method
    if raw_webhook_payload is not None:
        payment.raw_webhook_payload = raw_webhook_payload

    was_confirmed = booking.status == BookingStatus.CONFIRMED
    booking.status = BookingStatus.CONFIRMED

    seat_rows = (
        await db.execute(select(BookingSeat).where(BookingSeat.booking_id == booking.id))
    ).scalars().all()
    for seat in seat_rows:
        seat.status = SeatStatus.CONFIRMED

    if not was_confirmed:
        schedule = (
            await db.execute(
                select(TripSchedule)
                .where(TripSchedule.id == booking.schedule_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if schedule is not None:
            schedule.booked_count += booking.seat_count
            vehicle = (
                await db.execute(select(Vehicle).where(Vehicle.id == schedule.vehicle_id))
            ).scalar_one_or_none()
            if vehicle is not None and schedule.booked_count >= vehicle.total_seats:
                schedule.status = TripStatus.SOLD_OUT

    await db.commit()
    await db.refresh(payment)
    await db.refresh(booking)
    return payment, booking


async def fail_booking_payment(
    db: AsyncSession,
    razorpay_order_id: str,
    razorpay_payment_id: str | None = None,
    method: str | None = None,
    raw_webhook_payload: dict[str, Any] | None = None,
) -> None:
    """Mark payment FAILED and release locked seats if booking is still pending."""
    payment = (
        await db.execute(
            select(Payment).where(Payment.razorpay_order_id == razorpay_order_id)
        )
    ).scalar_one_or_none()
    if payment is None or payment.status == PaymentStatus.CAPTURED:
        return

    payment.status = PaymentStatus.FAILED
    if razorpay_payment_id is not None:
        payment.razorpay_payment_id = razorpay_payment_id
    if method is not None:
        payment.method = method
    if raw_webhook_payload is not None:
        payment.raw_webhook_payload = raw_webhook_payload

    booking = (
        await db.execute(select(Booking).where(Booking.id == payment.booking_id))
    ).scalar_one_or_none()
    if booking is not None and booking.status == BookingStatus.PENDING_PAYMENT:
        booking.status = BookingStatus.EXPIRED
        seat_rows = (
            await db.execute(select(BookingSeat).where(BookingSeat.booking_id == booking.id))
        ).scalars().all()
        for seat in seat_rows:
            if seat.status == SeatStatus.LOCKED:
                seat.status = SeatStatus.RELEASED

    await db.commit()
