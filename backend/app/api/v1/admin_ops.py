from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_admin
from app.models import Admin, BookingStatus, ExperienceCode
from app.schemas.admin_ops import (
    AdminBookingRow,
    AdminDashboardResponse,
    CancelRefundRequest,
    CancelRefundResponse,
)
from app.services import admin_ops_service

router = APIRouter(prefix="/admin", tags=["admin-ops"])


@router.get("/dashboard", response_model=AdminDashboardResponse)
async def get_admin_dashboard(
    db: Annotated[AsyncSession, Depends(get_db)],
    _current_admin: Annotated[Admin, Depends(get_current_admin)],
    trip_date: Annotated[date | None, Query()] = None,
    experience_code: Annotated[ExperienceCode | None, Query()] = None,
) -> AdminDashboardResponse:
    """Return live KPIs and per-vehicle occupancy bars."""
    return await admin_ops_service.get_dashboard(
        db=db,
        trip_date=trip_date,
        experience_code=experience_code,
    )


@router.get("/bookings", response_model=list[AdminBookingRow])
async def list_admin_bookings(
    db: Annotated[AsyncSession, Depends(get_db)],
    _current_admin: Annotated[Admin, Depends(get_current_admin)],
    trip_date: Annotated[date | None, Query()] = None,
    experience_code: Annotated[ExperienceCode | None, Query()] = None,
    vehicle_id: Annotated[int | None, Query()] = None,
    status: Annotated[BookingStatus | None, Query()] = None,
    room_number: Annotated[str | None, Query()] = None,
    phone: Annotated[str | None, Query()] = None,
) -> list[AdminBookingRow]:
    """List bookings with filters for date, experience, vehicle, status, room, and phone."""
    return await admin_ops_service.list_admin_bookings(
        db=db,
        trip_date=trip_date,
        experience_code=experience_code,
        vehicle_id=vehicle_id,
        status_filter=status,
        room_number=room_number,
        phone=phone,
    )


@router.post(
    "/bookings/{booking_id}/cancel-refund",
    response_model=CancelRefundResponse,
)
async def cancel_refund_booking(
    booking_id: int,
    payload: CancelRefundRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_admin: Annotated[Admin, Depends(get_current_admin)],
) -> CancelRefundResponse:
    """Admin-only booking cancellation and online/cash refund."""
    return await admin_ops_service.cancel_and_refund_booking(
        db=db,
        booking_id=booking_id,
        payload=payload,
        admin=current_admin,
    )


@router.get("/reports/ledger.xlsx")
async def download_ledger_xlsx(
    db: Annotated[AsyncSession, Depends(get_db)],
    _current_admin: Annotated[Admin, Depends(get_current_admin)],
) -> Response:
    """Download Excel bookings ledger."""
    data = await admin_ops_service.export_ledger_xlsx(db)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="bookings-ledger.xlsx"'},
    )


@router.get("/reports/ledger.csv")
async def download_ledger_csv(
    db: Annotated[AsyncSession, Depends(get_db)],
    _current_admin: Annotated[Admin, Depends(get_current_admin)],
) -> Response:
    """Download CSV bookings ledger."""
    data = await admin_ops_service.export_ledger_csv(db)
    return Response(
        content=data,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="bookings-ledger.csv"'},
    )


@router.get("/reports/manifest.pdf")
async def download_manifest_pdf(
    trip_date: Annotated[date, Query()],
    experience_code: Annotated[ExperienceCode, Query()],
    db: Annotated[AsyncSession, Depends(get_db)],
    _current_admin: Annotated[Admin, Depends(get_current_admin)],
) -> Response:
    """Download printable boarding manifest PDF for a departure."""
    data = await admin_ops_service.export_manifest_pdf(
        db=db,
        trip_date=trip_date,
        experience_code=experience_code,
    )
    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="manifest-{experience_code.value}-{trip_date.isoformat()}.pdf"'
            )
        },
    )
