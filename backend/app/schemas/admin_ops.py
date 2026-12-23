from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

from app.models import (
    BookingStatus,
    ExperienceCode,
    RefundMode,
    RefundStatus,
    VehicleType,
)


class VehicleOccupancyItem(BaseModel):
    schedule_id: int
    trip_date: date
    experience_code: ExperienceCode
    experience_title: str
    vehicle_id: int
    vehicle_name: str
    registration_no: str
    vehicle_type: VehicleType
    booked_count: int
    total_seats: int
    occupancy_percent: float


class AdminDashboardResponse(BaseModel):
    todays_confirmed_seats: int
    total_revenue: Decimal
    pending_locks: int
    online_refunds_total: Decimal
    cash_refunds_total: Decimal
    occupancy: list[VehicleOccupancyItem]


class AdminBookingRow(BaseModel):
    booking_id: int
    booking_ref: str
    trip_date: date
    experience_code: ExperienceCode
    experience_title: str
    schedule_id: int
    vehicle_id: int
    vehicle_name: str
    registration_no: str
    guest_name: str
    guest_age: int
    guest_email: str
    guest_phone: str
    pax_count: int
    seat_count: int
    seat_numbers: list[str]
    total_amount: Decimal
    status: BookingStatus
    created_at: datetime


class CancelRefundRequest(BaseModel):
    refund_mode: RefundMode
    amount: Decimal = Field(gt=0)
    reason: str = Field(min_length=3, max_length=500)
    cash_receipt_no: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def validate_refund(self) -> "CancelRefundRequest":
        self.reason = self.reason.strip()
        if self.cash_receipt_no is not None:
            self.cash_receipt_no = self.cash_receipt_no.strip() or None
        return self


class CancelRefundResponse(BaseModel):
    refund_id: int
    booking_id: int
    booking_ref: str
    booking_status: BookingStatus
    refund_mode: RefundMode
    amount: Decimal
    status: RefundStatus
    razorpay_refund_id: str | None
    cash_receipt_no: str | None
