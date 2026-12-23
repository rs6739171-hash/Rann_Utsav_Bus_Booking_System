from enum import StrEnum


class VehicleType(StrEnum):
    BUS = "BUS"
    TEMPO_TRAVELLER = "TEMPO_TRAVELLER"
    CAR = "CAR"
    OTHERS = "OTHERS"


class ExperienceCode(StrEnum):
    DHOLAVIRA_AM = "DHOLAVIRA_AM"
    DHOLAVIRA_PM = "DHOLAVIRA_PM"
    WHITE_RANN_SUNSET = "WHITE_RANN_SUNSET"


class TripStatus(StrEnum):
    OPEN = "OPEN"
    SOLD_OUT = "SOLD_OUT"
    CANCELLED = "CANCELLED"


class AdminRole(StrEnum):
    SUPER_ADMIN = "SUPER_ADMIN"
    TRAVEL_DESK = "TRAVEL_DESK"


class BookingStatus(StrEnum):
    PENDING_PAYMENT = "PENDING_PAYMENT"
    CONFIRMED = "CONFIRMED"
    CANCELLED_BY_ADMIN = "CANCELLED_BY_ADMIN"
    EXPIRED = "EXPIRED"


class SeatStatus(StrEnum):
    LOCKED = "LOCKED"
    CONFIRMED = "CONFIRMED"
    RELEASED = "RELEASED"


class PaymentStatus(StrEnum):
    CREATED = "CREATED"
    CAPTURED = "CAPTURED"
    FAILED = "FAILED"


class RefundMode(StrEnum):
    RAZORPAY_ONLINE = "RAZORPAY_ONLINE"
    CASH = "CASH"


class RefundStatus(StrEnum):
    INITIATED = "INITIATED"
    PROCESSED = "PROCESSED"
    FAILED = "FAILED"
