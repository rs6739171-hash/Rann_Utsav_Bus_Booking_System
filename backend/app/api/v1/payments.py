import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_guest
from app.models import Guest
from app.schemas.payment import PaymentVerifyRequest, PaymentVerifyResponse
from app.services import razorpay_service

router = APIRouter(tags=["payments"])


@router.post("/payments/verify", response_model=PaymentVerifyResponse)
async def verify_payment_endpoint(
    payload: PaymentVerifyRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_guest: Annotated[Guest, Depends(get_current_guest)],
) -> PaymentVerifyResponse:
    """Verify Razorpay checkout signature and confirm the guest's booking."""
    is_valid = razorpay_service.verify_razorpay_signature(
        razorpay_order_id=payload.razorpay_order_id,
        razorpay_payment_id=payload.razorpay_payment_id,
        razorpay_signature=payload.razorpay_signature,
    )
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Razorpay payment signature.",
        )

    payment, booking = await razorpay_service.confirm_booking_payment(
        db=db,
        razorpay_order_id=payload.razorpay_order_id,
        razorpay_payment_id=payload.razorpay_payment_id,
        razorpay_signature=payload.razorpay_signature,
        guest_id=current_guest.id,
    )
    return PaymentVerifyResponse(
        status="verified",
        booking_id=booking.id,
        booking_ref=booking.booking_ref,
        booking_status=booking.status,
        payment_status=payment.status,
    )


@router.post("/webhooks/razorpay")
async def razorpay_webhook_endpoint(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    x_razorpay_signature: Annotated[str | None, Header(alias="X-Razorpay-Signature")] = None,
) -> dict[str, str]:
    """Handle Razorpay payment.captured and payment.failed webhook events."""
    raw_body = await request.body()
    if not x_razorpay_signature or not razorpay_service.verify_webhook_signature(
        raw_body=raw_body,
        signature=x_razorpay_signature,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Razorpay webhook signature.",
        )

    payload: dict[str, Any] = json.loads(raw_body.decode("utf-8"))
    event = payload.get("event")
    payment_entity = (
        payload.get("payload", {}).get("payment", {}).get("entity", {})
    )
    order_id = payment_entity.get("order_id")
    payment_id = payment_entity.get("id")
    method = payment_entity.get("method")

    if event == "payment.captured" and order_id and payment_id:
        await razorpay_service.confirm_booking_payment(
            db=db,
            razorpay_order_id=order_id,
            razorpay_payment_id=payment_id,
            method=method,
            raw_webhook_payload=payload,
        )
    elif event == "payment.failed" and order_id:
        await razorpay_service.fail_booking_payment(
            db=db,
            razorpay_order_id=order_id,
            razorpay_payment_id=payment_id,
            method=method,
            raw_webhook_payload=payload,
        )

    return {"status": "ok"}
