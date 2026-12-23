import math
from datetime import date, timedelta
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Admin,
    AuditLog,
    BookingSeat,
    Experience,
    SeatStatus,
    TripSchedule,
    TripStatus,
    Vehicle,
    VehicleType,
)
from app.schemas.fleet import (
    AssignVehicleRequest,
    VehicleCreateRequest,
    VehicleUpdateRequest,
)


def default_layout_config(vehicle_type: VehicleType, total_seats: int) -> dict[str, Any]:
    """Return sensible default seating layout metadata per vehicle type."""
    if vehicle_type in {VehicleType.BUS, VehicleType.TEMPO_TRAVELLER}:
        return {
            "pattern": "2+1",
            "aisle_after_col": 2,
            "rows": math.ceil(total_seats / 3),
        }
    if vehicle_type == VehicleType.CAR:
        return {
            "pattern": "2+2",
            "aisle_after_col": None,
            "rows": math.ceil(total_seats / 4),
        }
    return {
        "pattern": "grid",
        "columns": 4,
        "rows": math.ceil(total_seats / 4),
    }


def _build_vehicle(payload: VehicleCreateRequest) -> Vehicle:
    layout = payload.layout_config or default_layout_config(
        payload.vehicle_type,
        payload.total_seats,
    )
    return Vehicle(
        vehicle_type=payload.vehicle_type,
        custom_type_label=payload.custom_type_label,
        registration_no=payload.registration_no,
        name=payload.name,
        total_seats=payload.total_seats,
        seat_numbers=payload.seat_numbers,
        layout_config=layout,
        is_active=True,
    )


async def create_vehicle(
    db: AsyncSession,
    payload: VehicleCreateRequest,
    admin: Admin,
) -> Vehicle:
    """Create a single vehicle and record an audit log entry."""
    existing = (
        await db.execute(
            select(Vehicle).where(Vehicle.registration_no == payload.registration_no)
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Vehicle with registration '{payload.registration_no}' already exists.",
        )

    vehicle = _build_vehicle(payload)
    db.add(vehicle)
    await db.flush()

    db.add(
        AuditLog(
            actor_type="ADMIN",
            actor_id=str(admin.id),
            action="VEHICLE_CREATED",
            entity_type="vehicle",
            entity_id=str(vehicle.id),
            metadata_json={
                "registration_no": vehicle.registration_no,
                "vehicle_type": vehicle.vehicle_type.value,
                "total_seats": vehicle.total_seats,
            },
        )
    )
    await db.commit()
    await db.refresh(vehicle)
    return vehicle


async def create_vehicles_bulk(
    db: AsyncSession,
    payloads: list[VehicleCreateRequest],
    admin: Admin,
) -> list[Vehicle]:
    """Atomically create multiple vehicles in a single transaction."""
    reg_nos = [p.registration_no for p in payloads]
    existing_regs = (
        await db.execute(
            select(Vehicle.registration_no).where(Vehicle.registration_no.in_(reg_nos))
        )
    ).scalars().all()
    if existing_regs:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Vehicles already exist: {', '.join(existing_regs)}",
        )

    created: list[Vehicle] = []
    for item in payloads:
        vehicle = _build_vehicle(item)
        db.add(vehicle)
        created.append(vehicle)

    await db.flush()

    for vehicle in created:
        db.add(
            AuditLog(
                actor_type="ADMIN",
                actor_id=str(admin.id),
                action="VEHICLE_CREATED_BULK",
                entity_type="vehicle",
                entity_id=str(vehicle.id),
                metadata_json={
                    "registration_no": vehicle.registration_no,
                    "vehicle_type": vehicle.vehicle_type.value,
                    "total_seats": vehicle.total_seats,
                },
            )
        )

    await db.commit()
    for vehicle in created:
        await db.refresh(vehicle)
    return created


async def list_vehicles(db: AsyncSession) -> list[Vehicle]:
    """Return all fleet vehicles ordered by ID."""
    result = await db.execute(select(Vehicle).order_by(Vehicle.id.asc()))
    return list(result.scalars().all())


async def update_vehicle(
    db: AsyncSession,
    vehicle_id: int,
    payload: VehicleUpdateRequest,
    admin: Admin,
) -> Vehicle:
    """Update vehicle status or seat configuration, blocking seat reduction with active bookings."""
    vehicle = (
        await db.execute(select(Vehicle).where(Vehicle.id == vehicle_id))
    ).scalar_one_or_none()
    if vehicle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehicle not found.",
        )

    if payload.seat_numbers is not None:
        new_seats = payload.seat_numbers
        removed_seats = set(vehicle.seat_numbers) - set(new_seats)
        is_reducing = len(new_seats) < vehicle.total_seats or bool(removed_seats)

        if is_reducing:
            active_future_seats = (
                await db.execute(
                    select(BookingSeat.seat_number)
                    .join(TripSchedule, BookingSeat.schedule_id == TripSchedule.id)
                    .where(
                        TripSchedule.vehicle_id == vehicle_id,
                        TripSchedule.trip_date >= date.today(),
                        BookingSeat.status.in_([SeatStatus.LOCKED, SeatStatus.CONFIRMED]),
                    )
                )
            ).scalars().all()

            if active_future_seats:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Cannot reduce or remove seats while active bookings exist for future dates.",
                )

        vehicle.seat_numbers = new_seats
        vehicle.total_seats = len(new_seats)

    if payload.is_active is not None:
        vehicle.is_active = payload.is_active
    if payload.name is not None:
        vehicle.name = payload.name
    if payload.layout_config is not None:
        vehicle.layout_config = payload.layout_config

    db.add(
        AuditLog(
            actor_type="ADMIN",
            actor_id=str(admin.id),
            action="VEHICLE_UPDATED",
            entity_type="vehicle",
            entity_id=str(vehicle.id),
            metadata_json={
                "is_active": vehicle.is_active,
                "total_seats": vehicle.total_seats,
            },
        )
    )
    await db.commit()
    await db.refresh(vehicle)
    return vehicle


async def assign_vehicle_to_schedules(
    db: AsyncSession,
    payload: AssignVehicleRequest,
    admin: Admin,
) -> list[TripSchedule]:
    """Attach an active vehicle to an experience for a date or date range."""
    vehicle = (
        await db.execute(select(Vehicle).where(Vehicle.id == payload.vehicle_id))
    ).scalar_one_or_none()
    if vehicle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehicle not found.",
        )
    if not vehicle.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot assign an inactive vehicle to trip schedules.",
        )

    if payload.experience_id is not None:
        exp_stmt = select(Experience).where(Experience.id == payload.experience_id)
    else:
        exp_stmt = select(Experience).where(Experience.code == payload.experience_code)

    experience = (await db.execute(exp_stmt)).scalar_one_or_none()
    if experience is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Experience not found.",
        )

    assert payload.start_date is not None and payload.end_date is not None
    dates: list[date] = []
    cur = payload.start_date
    while cur <= payload.end_date:
        dates.append(cur)
        cur += timedelta(days=1)

    existing_schedules = (
        await db.execute(
            select(TripSchedule).where(
                TripSchedule.experience_id == experience.id,
                TripSchedule.vehicle_id == vehicle.id,
                TripSchedule.trip_date.in_(dates),
            )
        )
    ).scalars().all()
    by_date = {s.trip_date: s for s in existing_schedules}

    result_schedules: list[TripSchedule] = []
    created_count = 0
    for d in dates:
        sched = by_date.get(d)
        if sched is None:
            sched = TripSchedule(
                trip_date=d,
                experience_id=experience.id,
                vehicle_id=vehicle.id,
                status=TripStatus.OPEN,
                booked_count=0,
            )
            db.add(sched)
            created_count += 1
        result_schedules.append(sched)

    await db.flush()

    db.add(
        AuditLog(
            actor_type="ADMIN",
            actor_id=str(admin.id),
            action="SCHEDULE_VEHICLE_ASSIGNED",
            entity_type="trip_schedule",
            entity_id=f"{experience.id}:{vehicle.id}",
            metadata_json={
                "experience_id": experience.id,
                "vehicle_id": vehicle.id,
                "start_date": payload.start_date.isoformat(),
                "end_date": payload.end_date.isoformat(),
                "created_count": created_count,
            },
        )
    )
    await db.commit()
    for sched in result_schedules:
        await db.refresh(sched)
    return result_schedules
