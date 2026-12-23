from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.models import BookingStatus, ExperienceCode, SeatStatus, VehicleType


class SeatMapItem(BaseModel):
    seat_number: str
    status: Literal["AVAILABLE", "LOCKED", "BOOKED"]


class VehicleScheduleAvailability(BaseModel):
    schedule_id: int
    vehicle_id: int
    vehicle_name: str
    vehicle_type: VehicleType
    custom_type_label: str | None
    registration_no: str
    total_seats: int
    remaining_seats: int
    layout_config: dict[str, Any] | None
    seat_map: list[SeatMapItem]


class PricingInfo(BaseModel):
    base_price: Decimal
    gst_percent: Decimal
    gst_amount: Decimal
    total_per_seat: Decimal


class AvailabilityResponse(BaseModel):
    trip_date: date
    experience_code: ExperienceCode
    experience_title: str
    status: Literal["AVAILABLE", "SOLD_OUT"]
    message: str | None = None
    total_remaining_seats: int
    pricing: PricingInfo
    schedules: list[VehicleScheduleAvailability]
    next_available_dates: list[date] = Field(default_factory=list)


class BookingLockRequest(BaseModel):
    schedule_id: int
    seat_numbers: list[str] = Field(min_length=1)
    passenger_names: list[str] = Field(min_length=1)
    non_refundable_accepted: bool


class BookingSeatSummary(BaseModel):
    seat_number: str
    passenger_name: str | None
    status: SeatStatus


class BookingLockResponse(BaseModel):
    booking_id: int
    booking_ref: str
    razorpay_order_id: str
    razorpay_key_id: str
    amount_paise: int
    schedule_id: int
    trip_date: date
    experience_code: ExperienceCode
    experience_title: str
    seat_count: int
    base_amount: Decimal
    gst_amount: Decimal
    total_amount: Decimal
    status: BookingStatus
    lock_expires_at: datetime
    seats: list[BookingSeatSummary]


class GuestBookingItem(BaseModel):
    booking_id: int
    booking_ref: str
    trip_date: date
    experience_code: ExperienceCode
    experience_title: str
    vehicle_name: str
    registration_no: str
    seat_count: int
    seat_numbers: list[str]
    base_amount: Decimal
    gst_amount: Decimal
    total_amount: Decimal
    status: BookingStatus
    created_at: datetime
