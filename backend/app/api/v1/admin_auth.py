from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_admin,
    verify_password,
)
from app.models import Admin, AdminRole
from app.schemas.auth import (
    AdminLoginRequest,
    AdminProfileResponse,
    AdminRefreshRequest,
    AdminTokenResponse,
)

router = APIRouter(prefix="/auth/admin", tags=["admin-auth"])


@router.post("/login", response_model=AdminTokenResponse)
async def admin_login(
    payload: AdminLoginRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminTokenResponse:
    """Authenticate an admin using email and Argon2 password hash."""
    admin = (
        await db.execute(select(Admin).where(Admin.email == payload.email))
    ).scalar_one_or_none()

    if admin is None or not verify_password(payload.password, admin.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not admin.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin account is inactive",
        )

    role = admin.role.value
    access_token = create_access_token(subject=str(admin.id), role=role)
    refresh_token = create_refresh_token(subject=str(admin.id), role=role)

    return AdminTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        role=role,
        admin=AdminProfileResponse(
            id=admin.id,
            full_name=admin.full_name,
            email=admin.email,
            role=role,
            is_active=admin.is_active,
        ),
    )


@router.post("/refresh", response_model=AdminTokenResponse)
async def admin_refresh(
    payload: AdminRefreshRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminTokenResponse:
    """Issue fresh access and refresh tokens from a valid admin refresh token."""
    claims = decode_token(payload.refresh_token)
    if claims.get("token_type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )
    role = claims.get("role")
    if role not in {AdminRole.SUPER_ADMIN.value, AdminRole.TRAVEL_DESK.value}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin refresh token required",
        )

    try:
        admin_id = int(claims["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
        ) from exc

    admin = (
        await db.execute(select(Admin).where(Admin.id == admin_id, Admin.is_active.is_(True)))
    ).scalar_one_or_none()
    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin account not found or inactive",
        )

    current_role = admin.role.value
    access_token = create_access_token(subject=str(admin.id), role=current_role)
    refresh_token = create_refresh_token(subject=str(admin.id), role=current_role)

    return AdminTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        role=current_role,
        admin=AdminProfileResponse(
            id=admin.id,
            full_name=admin.full_name,
            email=admin.email,
            role=current_role,
            is_active=admin.is_active,
        ),
    )


@router.get("/me", response_model=AdminProfileResponse)
async def get_admin_me(
    current_admin: Annotated[Admin, Depends(get_current_admin)],
) -> AdminProfileResponse:
    """Return the authenticated admin profile."""
    return AdminProfileResponse(
        id=current_admin.id,
        full_name=current_admin.full_name,
        email=current_admin.email,
        role=current_admin.role.value,
        is_active=current_admin.is_active,
    )
