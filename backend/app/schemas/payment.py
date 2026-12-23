from uuid import UUID

from pydantic import BaseModel

from app.models import BookingStatus, PaymentStatus


class PaymentVerifyRequest(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


class PaymentVerifyResponse(BaseModel):
    status: str
    booking_id: int
    booking_ref: str
    ticket_token: UUID
    booking_status: BookingStatus
    payment_status: PaymentStatus
