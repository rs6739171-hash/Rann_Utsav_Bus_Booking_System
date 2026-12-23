from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin
from app.models.enums import (
    AdminRole,
    BookingStatus,
    ExperienceCode,
    PaymentStatus,
    RefundMode,
    RefundStatus,
    SeatStatus,
    TripStatus,
    VehicleType,
)


class Vehicle(TimestampMixin, Base):
    """Fleet vehicle used for Vista Dome and Rann Utsav experiences."""

    __tablename__ = "vehicles"
    __table_args__ = (
        CheckConstraint("total_seats > 0", name="ck_vehicles_total_seats_positive"),
        CheckConstraint(
            "vehicle_type != 'OTHERS' OR custom_type_label IS NOT NULL",
            name="ck_vehicles_custom_type_label",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_type: Mapped[VehicleType] = mapped_column(
        Enum(VehicleType, name="vehicle_type_enum"),
        nullable=False,
    )
    custom_type_label: Mapped[str | None] = mapped_column(String(100), nullable=True)
    registration_no: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    total_seats: Mapped[int] = mapped_column(Integer, nullable=False)
    seat_numbers: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    layout_config: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )

    schedules: Mapped[list["TripSchedule"]] = relationship(back_populates="vehicle")


class Experience(TimestampMixin, Base):
    """Bookable tourism experience."""

    __tablename__ = "experiences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[ExperienceCode] = mapped_column(
        Enum(ExperienceCode, name="experience_code_enum"),
        unique=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    base_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    gst_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        default=Decimal("5.00"),
        server_default=text("5.00"),
        nullable=False,
    )
    reporting_time: Mapped[str] = mapped_column(String(50), nullable=False)
    departure_time: Mapped[str] = mapped_column(String(50), nullable=False)
    inclusions: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)

    schedules: Mapped[list["TripSchedule"]] = relationship(back_populates="experience")


class TripSchedule(TimestampMixin, Base):
    """Scheduled departure linking a date, experience, and vehicle."""

    __tablename__ = "trip_schedules"
    __table_args__ = (
        UniqueConstraint(
            "trip_date",
            "experience_id",
            "vehicle_id",
            name="uq_trip_schedules_date_exp_vehicle",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trip_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    experience_id: Mapped[int] = mapped_column(
        ForeignKey("experiences.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status: Mapped[TripStatus] = mapped_column(
        Enum(TripStatus, name="trip_status_enum"),
        default=TripStatus.OPEN,
        server_default=text("'OPEN'"),
        nullable=False,
    )
    booked_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )

    experience: Mapped["Experience"] = relationship(back_populates="schedules")
    vehicle: Mapped["Vehicle"] = relationship(back_populates="schedules")
    bookings: Mapped[list["Booking"]] = relationship(back_populates="schedule")
    seats: Mapped[list["BookingSeat"]] = relationship(back_populates="schedule")


class Guest(Base):
    """Guest profile for booking passengers."""

    __tablename__ = "guests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    phone: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    room_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    bookings: Mapped[list["Booking"]] = relationship(back_populates="guest")


class Admin(TimestampMixin, Base):
    """Internal staff and super-admin accounts."""

    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[AdminRole] = mapped_column(
        Enum(AdminRole, name="admin_role_enum"),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )

    processed_refunds: Mapped[list["Refund"]] = relationship(back_populates="processed_by_admin")


class Booking(Base):
    """Reservation record for a guest on a specific trip schedule."""

    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    booking_ref: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    guest_id: Mapped[int] = mapped_column(
        ForeignKey("guests.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    schedule_id: Mapped[int] = mapped_column(
        ForeignKey("trip_schedules.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    room_number_snapshot: Mapped[str | None] = mapped_column(String(50), nullable=True)
    seat_count: Mapped[int] = mapped_column(Integer, nullable=False)
    base_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    gst_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    non_refundable_accepted: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    status: Mapped[BookingStatus] = mapped_column(
        Enum(BookingStatus, name="booking_status_enum"),
        default=BookingStatus.PENDING_PAYMENT,
        server_default=text("'PENDING_PAYMENT'"),
        nullable=False,
        index=True,
    )
    lock_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    guest: Mapped["Guest"] = relationship(back_populates="bookings")
    schedule: Mapped["TripSchedule"] = relationship(back_populates="bookings")
    seats: Mapped[list["BookingSeat"]] = relationship(
        back_populates="booking",
        cascade="all, delete-orphan",
    )
    payments: Mapped[list["Payment"]] = relationship(back_populates="booking")
    refunds: Mapped[list["Refund"]] = relationship(back_populates="booking")


class BookingSeat(Base):
    """Seat allocation for a booking with partial unique index preventing double-booking."""

    __tablename__ = "booking_seats"
    __table_args__ = (
        Index(
            "uq_booking_seats_active_seat",
            "schedule_id",
            "seat_number",
            unique=True,
            postgresql_where=text("status IN ('LOCKED', 'CONFIRMED')"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    schedule_id: Mapped[int] = mapped_column(
        ForeignKey("trip_schedules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    booking_id: Mapped[int] = mapped_column(
        ForeignKey("bookings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    seat_number: Mapped[str] = mapped_column(String(16), nullable=False)
    passenger_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    status: Mapped[SeatStatus] = mapped_column(
        Enum(SeatStatus, name="seat_status_enum"),
        default=SeatStatus.LOCKED,
        server_default=text("'LOCKED'"),
        nullable=False,
    )

    schedule: Mapped["TripSchedule"] = relationship(back_populates="seats")
    booking: Mapped["Booking"] = relationship(back_populates="seats")


class Payment(TimestampMixin, Base):
    """Razorpay payment order and capture records."""

    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    booking_id: Mapped[int] = mapped_column(
        ForeignKey("bookings.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    razorpay_order_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    razorpay_payment_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        index=True,
    )
    razorpay_signature: Mapped[str | None] = mapped_column(String(255), nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    method: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus, name="payment_status_enum"),
        default=PaymentStatus.CREATED,
        server_default=text("'CREATED'"),
        nullable=False,
    )
    raw_webhook_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    booking: Mapped["Booking"] = relationship(back_populates="payments")
    refunds: Mapped[list["Refund"]] = relationship(back_populates="payment")


class Refund(Base):
    """Online or cash refund processed by an admin."""

    __tablename__ = "refunds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    booking_id: Mapped[int] = mapped_column(
        ForeignKey("bookings.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    payment_id: Mapped[int | None] = mapped_column(
        ForeignKey("payments.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    refund_mode: Mapped[RefundMode] = mapped_column(
        Enum(RefundMode, name="refund_mode_enum"),
        nullable=False,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    razorpay_refund_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    cash_receipt_no: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    processed_by_admin_id: Mapped[int] = mapped_column(
        ForeignKey("admins.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status: Mapped[RefundStatus] = mapped_column(
        Enum(RefundStatus, name="refund_status_enum"),
        default=RefundStatus.INITIATED,
        server_default=text("'INITIATED'"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    booking: Mapped["Booking"] = relationship(back_populates="refunds")
    payment: Mapped["Payment | None"] = relationship(back_populates="refunds")
    processed_by_admin: Mapped["Admin"] = relationship(back_populates="processed_refunds")


class AuditLog(Base):
    """Immutable audit trail for admin, guest, and system actions."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    actor_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
