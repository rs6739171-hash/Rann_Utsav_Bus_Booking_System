from pydantic import BaseModel, EmailStr, Field


class AdminLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class AdminRefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class AdminProfileResponse(BaseModel):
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
