from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.redis import get_redis
from app.core.security import (
    GUEST_COOKIE_NAME,
    GUEST_TOKEN_EXPIRE_HOURS,
    create_access_token,
    get_current_guest,
)
from app.models import Guest
from app.schemas.auth import (
    GuestProfileResponse,
    GuestSendOTPRequest,
    GuestSendOTPResponse,
    GuestTokenResponse,
    GuestVerifyOTPRequest,
)
from app.services.otp_service import send_guest_otp, verify_guest_otp

router = APIRouter(prefix="/auth/guest", tags=["guest-auth"])


@router.post("/send-otp", response_model=GuestSendOTPResponse)
async def send_otp(
    payload: GuestSendOTPRequest,
    redis: Annotated[Redis, Depends(get_redis)],
) -> GuestSendOTPResponse:
    """Send a 6-digit OTP to a 10-digit Indian mobile number."""
    ttl = await send_guest_otp(
        redis=redis,
        phone=payload.phone,
        full_name=payload.full_name,
        email=payload.email,
        room_number=payload.room_number,
    )
    return GuestSendOTPResponse(
        message="OTP sent successfully.",
        expires_in_seconds=ttl,
    )


@router.post("/verify-otp", response_model=GuestTokenResponse)
async def verify_otp(
    payload: GuestVerifyOTPRequest,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> GuestTokenResponse:
    """Verify OTP, upsert guest profile with latest room_number, and issue JWT."""
    meta = await verify_guest_otp(redis=redis, phone=payload.phone, otp=payload.otp)

    guest = (
        await db.execute(select(Guest).where(Guest.phone == payload.phone))
    ).scalar_one_or_none()

    if guest is None:
        guest = Guest(
            full_name=meta["full_name"],
            email=meta.get("email"),
            phone=payload.phone,
            room_number=meta.get("room_number"),
            is_verified=True,
        )
        db.add(guest)
    else:
        guest.full_name = meta["full_name"]
        if meta.get("email") is not None:
            guest.email = meta["email"]
        if meta.get("room_number") is not None:
            guest.room_number = meta["room_number"]
        guest.is_verified = True

    await db.commit()
    await db.refresh(guest)

    access_token = create_access_token(
        subject=str(guest.id),
        role="GUEST",
        extra_claims={"phone": guest.phone},
        expires_delta=timedelta(hours=GUEST_TOKEN_EXPIRE_HOURS),
    )

    settings = get_settings()
    response.set_cookie(
        key=GUEST_COOKIE_NAME,
        value=access_token,
        httponly=True,
        samesite="lax",
        secure=settings.APP_ENV.lower() == "production",
        max_age=GUEST_TOKEN_EXPIRE_HOURS * 3600,
    )

    return GuestTokenResponse(
        access_token=access_token,
        guest=GuestProfileResponse.model_validate(guest),
    )


@router.get("/me", response_model=GuestProfileResponse)
async def get_guest_me(
    current_guest: Annotated[Guest, Depends(get_current_guest)],
) -> GuestProfileResponse:
    """Return the authenticated guest profile."""
    return GuestProfileResponse.model_validate(current_guest)
