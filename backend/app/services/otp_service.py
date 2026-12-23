import json
import logging
import secrets
from typing import Any, Protocol

import httpx
from fastapi import HTTPException, status
from redis.asyncio import Redis

from app.core.config import get_settings
from app.core.security import hash_otp, verify_otp_hash

logger = logging.getLogger(__name__)

OTP_TTL_SECONDS = 300  # 5 minutes
RESEND_COOLDOWN_SECONDS = 60
HOURLY_LIMIT_SECONDS = 3600
MAX_SENDS_PER_HOUR = 5
MAX_VERIFY_ATTEMPTS = 3


class SMSProvider(Protocol):
    """Protocol for outbound OTP SMS providers."""

    async def send_otp(self, phone: str, otp: str) -> None: ...


class ConsoleSMSProvider:
    """Local development SMS provider that logs OTPs to stdout/logger."""

    async def send_otp(self, phone: str, otp: str) -> None:
        logger.info("[LOCAL SMS] OTP for +91%s is %s", phone, otp)
        print(f"[LOCAL SMS] OTP for +91{phone} is {otp}")


class MSG91SMSProvider:
    """Production SMS provider using MSG91 OTP v5 API."""

    API_URL = "https://control.msg91.com/api/v5/otp"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def send_otp(self, phone: str, otp: str) -> None:
        headers = {
            "authkey": self.api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "mobile": f"91{phone}",
            "otp": otp,
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(self.API_URL, json=payload, headers=headers)
            response.raise_for_status()


def get_sms_provider() -> SMSProvider:
    """Return ConsoleSMSProvider when APP_ENV=local, otherwise MSG91SMSProvider."""
    settings = get_settings()
    if settings.APP_ENV.lower() in {"local", "test"}:
        return ConsoleSMSProvider()
    return MSG91SMSProvider(api_key=settings.SMS_API_KEY)


def generate_otp() -> str:
    """Generate a cryptographically random 6-digit OTP."""
    return f"{secrets.randbelow(900000) + 100000:06d}"


async def send_guest_otp(
    redis: Redis,
    phone: str,
    full_name: str,
    email: str | None,
    room_number: str | None,
    sms_provider: SMSProvider | None = None,
) -> int:
    """Generate and store a hashed OTP in Redis with cooldown and hourly rate limits."""
    cooldown_key = f"otp:cooldown:{phone}"
    hourly_key = f"otp:hourly:{phone}"
    code_key = f"otp:code:{phone}"

    if await redis.exists(cooldown_key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Please wait 60 seconds before requesting another OTP.",
        )

    hourly_count = await redis.incr(hourly_key)
    if hourly_count == 1:
        await redis.expire(hourly_key, HOURLY_LIMIT_SECONDS)
    if hourly_count > MAX_SENDS_PER_HOUR:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Maximum OTP requests per hour exceeded. Please try again later.",
        )

    otp = generate_otp()
    record = {
        "otp_hash": hash_otp(phone, otp),
        "attempts": 0,
        "full_name": full_name,
        "email": email,
        "room_number": room_number,
    }
    await redis.set(code_key, json.dumps(record), ex=OTP_TTL_SECONDS)
    await redis.set(cooldown_key, "1", ex=RESEND_COOLDOWN_SECONDS)

    provider = sms_provider or get_sms_provider()
    await provider.send_otp(phone, otp)
    return OTP_TTL_SECONDS


async def verify_guest_otp(redis: Redis, phone: str, otp: str) -> dict[str, Any]:
    """Verify a guest OTP (max 3 attempts) and return the stored guest metadata."""
    code_key = f"otp:code:{phone}"
    raw = await redis.get(code_key)
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="OTP expired or not found. Please request a new OTP.",
        )

    record: dict[str, Any] = json.loads(raw)
    attempts = int(record.get("attempts", 0))
    if attempts >= MAX_VERIFY_ATTEMPTS:
        await redis.delete(code_key)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Maximum OTP verification attempts exceeded. Please request a new OTP.",
        )

    if not verify_otp_hash(phone, otp, record["otp_hash"]):
        attempts += 1
        if attempts >= MAX_VERIFY_ATTEMPTS:
            await redis.delete(code_key)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid OTP. Maximum attempts exceeded; please request a new OTP.",
            )
        record["attempts"] = attempts
        ttl = await redis.ttl(code_key)
        await redis.set(
            code_key,
            json.dumps(record),
            ex=ttl if ttl and ttl > 0 else OTP_TTL_SECONDS,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid OTP.",
        )

    await redis.delete(code_key)
    return record
