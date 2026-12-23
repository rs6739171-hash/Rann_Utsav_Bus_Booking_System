import csv
from datetime import date
from decimal import Decimal
from io import BytesIO, StringIO

from fastapi import HTTPException, status
from openpyxl import Workbook
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Admin,
    AuditLog,
    Booking,
    BookingSeat,
    BookingStatus,
    Experience,
    ExperienceCode,
    Payment,
    PaymentStatus,
    Refund,
    RefundMode,
    RefundStatus,
    SeatStatus,
    TripSchedule,
    TripStatus,
    Vehicle,
)
from app.schemas.admin_ops import (
    AdminBookingRow,
    AdminDashboardResponse,
    CancelRefundRequest,
    CancelRefundResponse,
    VehicleOccupancyItem,
)
from app.services.razorpay_service import get_razorpay_client, to_paise


async def get_dashboard(
    db: AsyncSession,
    trip_date: date | None = None,
    experience_code: ExperienceCode | None = None,
) -> AdminDashboardResponse:
    """Compute live KPIs and per-vehicle occupancy for the admin dashboard."""
    today = date.today()

    todays_confirmed = (
        await db.execute(
            select(func.coalesce(func.sum(Booking.seat_count), 0))
            .join(TripSchedule, Booking.schedule_id == TripSchedule.id)
            .where(
                Booking.status == BookingStatus.CONFIRMED,
                TripSchedule.trip_date == today,
            )
        )
    ).scalar_one()

    total_revenue = (
        await db.execute(
            select(func.coalesce(func.sum(Booking.total_amount), Decimal("0.00"))).where(
                Booking.status == BookingStatus.CONFIRMED
            )
        )
    ).scalar_one()

    pending_locks = (
        await db.execute(
            select(func.count(Booking.id)).where(
                Booking.status == BookingStatus.PENDING_PAYMENT
            )
        )
    ).scalar_one()

    online_refunds = (
        await db.execute(
            select(func.coalesce(func.sum(Refund.amount), Decimal("0.00"))).where(
                Refund.refund_mode == RefundMode.RAZORPAY_ONLINE
            )
        )
    ).scalar_one()

    cash_refunds = (
        await db.execute(
            select(func.coalesce(func.sum(Refund.amount), Decimal("0.00"))).where(
                Refund.refund_mode == RefundMode.CASH
            )
        )
    ).scalar_one()

    filter_date = trip_date or today
    stmt = (
        select(TripSchedule, Experience, Vehicle)
        .join(Experience, TripSchedule.experience_id == Experience.id)
        .join(Vehicle, TripSchedule.vehicle_id == Vehicle.id)
        .where(TripSchedule.trip_date == filter_date)
        .order_by(Experience.id.asc(), Vehicle.id.asc())
    )
    if experience_code is not None:
        stmt = stmt.where(Experience.code == experience_code)

    occ_rows = (await db.execute(stmt)).all()
    occupancy = [
        VehicleOccupancyItem(
            schedule_id=sched.id,
            trip_date=sched.trip_date,
            experience_code=exp.code,
            experience_title=exp.title,
            vehicle_id=veh.id,
            vehicle_name=veh.name,
            registration_no=veh.registration_no,
            vehicle_type=veh.vehicle_type,
            booked_count=sched.booked_count,
            total_seats=veh.total_seats,
            occupancy_percent=round((sched.booked_count / veh.total_seats) * 100, 1)
            if veh.total_seats > 0
            else 0.0,
        )
        for sched, exp, veh in occ_rows
    ]

    return AdminDashboardResponse(
        todays_confirmed_seats=int(todays_confirmed or 0),
        total_revenue=Decimal(total_revenue or 0),
        pending_locks=int(pending_locks or 0),
        online_refunds_total=Decimal(online_refunds or 0),
        cash_refunds_total=Decimal(cash_refunds or 0),
        occupancy=occupancy,
    )


async def list_admin_bookings(
    db: AsyncSession,
    trip_date: date | None = None,
    experience_code: ExperienceCode | None = None,
    vehicle_id: int | None = None,
    status_filter: BookingStatus | None = None,
    email: str | None = None,
    phone: str | None = None,
) -> list[AdminBookingRow]:
    """List bookings with optional filters for the admin bookings table."""
    stmt = (
        select(Booking, TripSchedule, Experience, Vehicle)
        .join(TripSchedule, Booking.schedule_id == TripSchedule.id)
        .join(Experience, TripSchedule.experience_id == Experience.id)
        .join(Vehicle, TripSchedule.vehicle_id == Vehicle.id)
        .order_by(Booking.created_at.desc())
    )
    if trip_date is not None:
        stmt = stmt.where(TripSchedule.trip_date == trip_date)
    if experience_code is not None:
        stmt = stmt.where(Experience.code == experience_code)
    if vehicle_id is not None:
        stmt = stmt.where(Vehicle.id == vehicle_id)
    if status_filter is not None:
        stmt = stmt.where(Booking.status == status_filter)
    if email:
        stmt = stmt.where(Booking.guest_email.ilike(f"%{email.strip()}%"))
    if phone:
        stmt = stmt.where(Booking.guest_phone.ilike(f"%{phone.strip()}%"))

    rows = (await db.execute(stmt)).all()
    items: list[AdminBookingRow] = []
    for booking, sched, exp, veh in rows:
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
            AdminBookingRow(
                booking_id=booking.id,
                booking_ref=booking.booking_ref,
                trip_date=sched.trip_date,
                experience_code=exp.code,
                experience_title=exp.title,
                schedule_id=sched.id,
                vehicle_id=veh.id,
                vehicle_name=veh.name,
                registration_no=veh.registration_no,
                guest_name=booking.guest_name,
                guest_age=booking.guest_age,
                guest_email=booking.guest_email,
                guest_phone=booking.guest_phone,
                pax_count=booking.pax_count,
                seat_count=booking.seat_count,
                seat_numbers=seat_nums,
                total_amount=booking.total_amount,
                status=booking.status,
                created_at=booking.created_at,
            )
        )
    return items


async def cancel_and_refund_booking(
    db: AsyncSession,
    booking_id: int,
    payload: CancelRefundRequest,
    admin: Admin,
) -> CancelRefundResponse:
    """Admin-only cancellation and online/cash refund for a confirmed booking."""
    booking = (
        await db.execute(select(Booking).where(Booking.id == booking_id))
    ).scalar_one_or_none()
    if booking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found.",
        )
    if booking.status != BookingStatus.CONFIRMED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only CONFIRMED bookings can be cancelled and refunded.",
        )
    if payload.amount > booking.total_amount:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Refund amount cannot exceed booking total_amount.",
        )

    payment = (
        await db.execute(
            select(Payment).where(
                Payment.booking_id == booking.id,
                Payment.status == PaymentStatus.CAPTURED,
            )
        )
    ).scalar_one_or_none()

    razorpay_refund_id: str | None = None
    refund_status = RefundStatus.PROCESSED

    if payload.refund_mode == RefundMode.RAZORPAY_ONLINE:
        if payment is None or not payment.razorpay_payment_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No captured Razorpay payment found for online refund.",
            )
        rzp_client = get_razorpay_client()
        rzp_resp = rzp_client.payment.refund(
            payment.razorpay_payment_id,
            {"amount": to_paise(payload.amount), "notes": {"reason": payload.reason}},
        )
        razorpay_refund_id = rzp_resp.get("id")
        refund_status = RefundStatus.INITIATED

    booking.status = BookingStatus.CANCELLED_BY_ADMIN

    seat_rows = (
        await db.execute(select(BookingSeat).where(BookingSeat.booking_id == booking.id))
    ).scalars().all()
    for seat in seat_rows:
        seat.status = SeatStatus.RELEASED

    schedule = (
        await db.execute(
            select(TripSchedule)
            .where(TripSchedule.id == booking.schedule_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if schedule is not None:
        schedule.booked_count = max(0, schedule.booked_count - booking.seat_count)
        if schedule.status == TripStatus.SOLD_OUT:
            schedule.status = TripStatus.OPEN

    refund = Refund(
        booking_id=booking.id,
        payment_id=payment.id if payment else None,
        refund_mode=payload.refund_mode,
        amount=payload.amount,
        razorpay_refund_id=razorpay_refund_id,
        cash_receipt_no=payload.cash_receipt_no,
        reason=payload.reason,
        processed_by_admin_id=admin.id,
        status=refund_status,
    )
    db.add(refund)
    await db.flush()

    db.add(
        AuditLog(
            actor_type="ADMIN",
            actor_id=str(admin.id),
            action="BOOKING_CANCELLED_AND_REFUNDED",
            entity_type="booking",
            entity_id=str(booking.id),
            metadata_json={
                "booking_ref": booking.booking_ref,
                "refund_mode": payload.refund_mode.value,
                "amount": str(payload.amount),
                "reason": payload.reason,
            },
        )
    )
    await db.commit()
    await db.refresh(refund)

    return CancelRefundResponse(
        refund_id=refund.id,
        booking_id=booking.id,
        booking_ref=booking.booking_ref,
        booking_status=booking.status,
        refund_mode=refund.refund_mode,
        amount=refund.amount,
        status=refund.status,
        razorpay_refund_id=refund.razorpay_refund_id,
        cash_receipt_no=refund.cash_receipt_no,
    )


async def export_ledger_xlsx(db: AsyncSession) -> bytes:
    """Export all bookings to an Excel (.xlsx) ledger."""
    rows = await list_admin_bookings(db)
    wb = Workbook()
    ws = wb.active
    ws.title = "Bookings Ledger"
    ws.append(
        [
            "Booking Ref",
            "Trip Date",
            "Experience",
            "Vehicle",
            "Registration No",
            "Guest Name",
            "Age",
            "Email",
            "Phone",
            "Pax",
            "Seats",
            "Seat Count",
            "Total Amount (INR)",
            "Status",
        ]
    )
    for r in rows:
        ws.append(
            [
                r.booking_ref,
                r.trip_date.isoformat(),
                r.experience_title,
                r.vehicle_name,
                r.registration_no,
                r.guest_name,
                r.guest_age,
                r.guest_email,
                r.guest_phone,
                r.pax_count,
                ", ".join(r.seat_numbers),
                r.seat_count,
                float(r.total_amount),
                r.status.value,
            ]
        )
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


async def export_ledger_csv(db: AsyncSession) -> str:
    """Export all bookings to CSV."""
    rows = await list_admin_bookings(db)
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "booking_ref",
            "trip_date",
            "experience",
            "vehicle",
            "registration_no",
            "guest_name",
            "guest_age",
            "guest_email",
            "guest_phone",
            "pax_count",
            "seats",
            "seat_count",
            "total_amount",
            "status",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r.booking_ref,
                r.trip_date.isoformat(),
                r.experience_title,
                r.vehicle_name,
                r.registration_no,
                r.guest_name,
                r.guest_age,
                r.guest_email,
                r.guest_phone,
                r.pax_count,
                "|".join(r.seat_numbers),
                r.seat_count,
                f"{r.total_amount:.2f}",
                r.status.value,
            ]
        )
    return buf.getvalue()


async def export_manifest_pdf(
    db: AsyncSession,
    trip_date: date,
    experience_code: ExperienceCode,
) -> bytes:
    """Generate a printable boarding manifest PDF for a date and experience."""
    rows = await list_admin_bookings(
        db=db,
        trip_date=trip_date,
        experience_code=experience_code,
        status_filter=BookingStatus.CONFIRMED,
    )

    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    _width, height = A4

    c.setFont("Helvetica-Bold", 14)
    c.drawString(
        20 * mm,
        height - 20 * mm,
        f"Lallooji & Sons — Boarding Manifest ({experience_code.value})",
    )
    c.setFont("Helvetica", 10)
    c.drawString(20 * mm, height - 27 * mm, f"Trip Date: {trip_date.isoformat()}")

    y = height - 40 * mm
    c.setFont("Helvetica-Bold", 9)
    c.drawString(20 * mm, y, "Ref")
    c.drawString(52 * mm, y, "Guest / Email")
    c.drawString(102 * mm, y, "Phone")
    c.drawString(130 * mm, y, "Pax")
    c.drawString(145 * mm, y, "Vehicle")
    c.drawString(175 * mm, y, "Seats")
    y -= 6 * mm

    c.setFont("Helvetica", 9)
    for r in rows:
        if y < 20 * mm:
            c.showPage()
            y = height - 20 * mm
            c.setFont("Helvetica", 9)
        c.drawString(20 * mm, y, r.booking_ref)
        c.drawString(52 * mm, y, f"{r.guest_name[:17]} ({r.guest_age})")
        c.drawString(102 * mm, y, r.guest_phone)
        c.drawString(130 * mm, y, str(r.pax_count))
        c.drawString(145 * mm, y, r.registration_no)
        c.drawString(175 * mm, y, ",".join(r.seat_numbers))
        y -= 5.5 * mm

    if not rows:
        c.drawString(20 * mm, y, "No confirmed bookings for this departure.")

    c.showPage()
    c.save()
    return buf.getvalue()
