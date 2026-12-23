from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.config import get_settings
from app.models import ExperienceCode, TripStatus, VehicleType


def _validate_unique_seats(seats: list[str]) -> list[str]:
    cleaned = [s.strip() for s in seats]
    if any(not s for s in cleaned):
        raise ValueError("Seat numbers cannot be empty strings.")
    if len(set(cleaned)) != len(cleaned):
        raise ValueError("Seat numbers must be unique.")
    return cleaned


class VehicleCreateRequest(BaseModel):
    vehicle_type: VehicleType
    custom_type_label: str | None = Field(default=None, max_length=100)
    registration_no: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=120)
    total_seats: int = Field(ge=1)
    seat_numbers: list[str] | None = None
    layout_config: dict[str, Any] | None = None

    @model_validator(mode="after")
    def validate_vehicle_fields(self) -> "VehicleCreateRequest":
        self.registration_no = self.registration_no.strip().upper()
        self.name = self.name.strip()

        if self.vehicle_type == VehicleType.OTHERS:
            if not self.custom_type_label or not self.custom_type_label.strip():
                raise ValueError(
                    "custom_type_label is required when vehicle_type is OTHERS."
                )
            self.custom_type_label = self.custom_type_label.strip()
        elif self.custom_type_label is not None:
            self.custom_type_label = self.custom_type_label.strip() or None

        if self.seat_numbers is None:
            self.seat_numbers = [str(i) for i in range(1, self.total_seats + 1)]
        else:
            self.seat_numbers = _validate_unique_seats(self.seat_numbers)
            if len(self.seat_numbers) != self.total_seats:
                raise ValueError(
                    "len(seat_numbers) must equal total_seats."
                )

        return self


class VehicleBulkCreateRequest(BaseModel):
    vehicles: list[VehicleCreateRequest] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_registrations(self) -> "VehicleBulkCreateRequest":
        regs = [v.registration_no for v in self.vehicles]
        if len(set(regs)) != len(regs):
            raise ValueError("Duplicate registration_no values in bulk request.")
        return self


class VehicleUpdateRequest(BaseModel):
    is_active: bool | None = None
    name: str | None = Field(default=None, min_length=1, max_length=120)
    seat_numbers: list[str] | None = None
    layout_config: dict[str, Any] | None = None

    @model_validator(mode="after")
    def validate_update(self) -> "VehicleUpdateRequest":
        if self.name is not None:
            self.name = self.name.strip()
        if self.seat_numbers is not None:
            if len(self.seat_numbers) < 1:
                raise ValueError("seat_numbers must contain at least 1 seat.")
            self.seat_numbers = _validate_unique_seats(self.seat_numbers)
        return self


class VehicleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_type: VehicleType
    custom_type_label: str | None
    registration_no: str
    name: str
    total_seats: int
    seat_numbers: list[str]
    layout_config: dict[str, Any] | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AssignVehicleRequest(BaseModel):
    vehicle_id: int
    experience_id: int | None = None
    experience_code: ExperienceCode | None = None
    trip_date: date | None = None
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="after")
    def validate_assignment(self) -> "AssignVehicleRequest":
        if self.experience_id is None and self.experience_code is None:
            raise ValueError("Either experience_id or experience_code must be provided.")

        if self.trip_date is not None:
            if self.start_date is not None or self.end_date is not None:
                raise ValueError("Provide either trip_date or start_date/end_date, not both.")
            self.start_date = self.trip_date
            self.end_date = self.trip_date
        else:
            if self.start_date is None or self.end_date is None:
                raise ValueError("Both start_date and end_date are required for a date range.")
            if self.start_date > self.end_date:
                raise ValueError("start_date must be on or before end_date.")

        booking_end = get_settings().BOOKING_END_DATE
        if self.end_date > booking_end:
            raise ValueError(
                f"end_date cannot exceed booking season end date ({booking_end.isoformat()})."
            )
        return self


class TripScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trip_date: date
    experience_id: int
    vehicle_id: int
    status: TripStatus
    booked_count: int


class AssignVehicleResponse(BaseModel):
    assigned_count: int
    schedules: list[TripScheduleResponse]
