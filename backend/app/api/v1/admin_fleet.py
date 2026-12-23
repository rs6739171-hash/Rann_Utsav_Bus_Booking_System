from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_admin
from app.models import Admin
from app.schemas.fleet import (
    AssignVehicleRequest,
    AssignVehicleResponse,
    TripScheduleResponse,
    VehicleBulkCreateRequest,
    VehicleCreateRequest,
    VehicleResponse,
    VehicleUpdateRequest,
)
from app.services import fleet_service

router = APIRouter(prefix="/admin", tags=["admin-fleet"])


@router.post(
    "/vehicles",
    response_model=VehicleResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_vehicle_endpoint(
    payload: VehicleCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_admin: Annotated[Admin, Depends(get_current_admin)],
) -> VehicleResponse:
    """Create a single fleet vehicle."""
    vehicle = await fleet_service.create_vehicle(db=db, payload=payload, admin=current_admin)
    return VehicleResponse.model_validate(vehicle)


@router.post(
    "/vehicles/bulk",
    response_model=list[VehicleResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_vehicles_bulk_endpoint(
    payload: VehicleBulkCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_admin: Annotated[Admin, Depends(get_current_admin)],
) -> list[VehicleResponse]:
    """Atomically create multiple fleet vehicles in a single transaction."""
    vehicles = await fleet_service.create_vehicles_bulk(
        db=db,
        payloads=payload.vehicles,
        admin=current_admin,
    )
    return [VehicleResponse.model_validate(v) for v in vehicles]


@router.get("/vehicles", response_model=list[VehicleResponse])
async def list_vehicles_endpoint(
    db: Annotated[AsyncSession, Depends(get_db)],
    _current_admin: Annotated[Admin, Depends(get_current_admin)],
) -> list[VehicleResponse]:
    """List all fleet vehicles."""
    vehicles = await fleet_service.list_vehicles(db=db)
    return [VehicleResponse.model_validate(v) for v in vehicles]


@router.patch("/vehicles/{vehicle_id}", response_model=VehicleResponse)
async def update_vehicle_endpoint(
    vehicle_id: int,
    payload: VehicleUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_admin: Annotated[Admin, Depends(get_current_admin)],
) -> VehicleResponse:
    """Toggle is_active or update seat_numbers/metadata for a vehicle."""
    vehicle = await fleet_service.update_vehicle(
        db=db,
        vehicle_id=vehicle_id,
        payload=payload,
        admin=current_admin,
    )
    return VehicleResponse.model_validate(vehicle)


@router.post(
    "/schedules/assign-vehicle",
    response_model=AssignVehicleResponse,
    status_code=status.HTTP_201_CREATED,
)
async def assign_vehicle_endpoint(
    payload: AssignVehicleRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_admin: Annotated[Admin, Depends(get_current_admin)],
) -> AssignVehicleResponse:
    """Attach an active vehicle to an experience for a date or date range."""
    schedules = await fleet_service.assign_vehicle_to_schedules(
        db=db,
        payload=payload,
        admin=current_admin,
    )
    return AssignVehicleResponse(
        assigned_count=len(schedules),
        schedules=[TripScheduleResponse.model_validate(s) for s in schedules],
    )
