from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

IndianPhone = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^[6-9]\d{9}$"),
]
OtpCode = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^\d{6}$"),
]


class GuestSendOTPRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    email: EmailStr | None = None
    phone: IndianPhone
    room_number: str | None = Field(default=None, max_length=50)


class GuestSendOTPResponse(BaseModel):
    message: str
    expires_in_seconds: int = 300


class GuestVerifyOTPRequest(BaseModel):
    phone: IndianPhone
    otp: OtpCode


class GuestProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str | None
    phone: str
    room_number: str | None
    is_verified: bool
    created_at: datetime


class GuestTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str = "GUEST"
    guest: GuestProfileResponse


class AdminLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class AdminRefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class AdminProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: str
    is_active: bool


class AdminTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: str
    admin: AdminProfileResponse
