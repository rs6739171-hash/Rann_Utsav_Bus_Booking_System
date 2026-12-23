import asyncio
from datetime import date, timedelta
from decimal import Decimal

from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.models import (
    Admin,
    AdminRole,
    Experience,
    ExperienceCode,
    TripSchedule,
    TripStatus,
    Vehicle,
    VehicleType,
)

password_hasher = PasswordHash.recommended()
SEAT_NUMBERS_23 = [str(i) for i in range(1, 24)]


async def seed_vehicles(session: AsyncSession) -> dict[str, Vehicle]:
    """Idempotently seed the two default Vista Dome buses."""
    defaults = [
        {
            "registration_no": "GJ18ZT5255",
            "name": "Vista Dome Bus 1",
            "vehicle_type": VehicleType.BUS,
            "total_seats": 23,
            "seat_numbers": SEAT_NUMBERS_23,
            "is_active": True,
        },
        {
            "registration_no": "GJ18ZT5231",
            "name": "Vista Dome Bus 2",
            "vehicle_type": VehicleType.BUS,
            "total_seats": 23,
            "seat_numbers": SEAT_NUMBERS_23,
            "is_active": True,
        },
    ]
    vehicles: dict[str, Vehicle] = {}
    for item in defaults:
        stmt = select(Vehicle).where(Vehicle.registration_no == item["registration_no"])
        existing = (await session.execute(stmt)).scalar_one_or_none()
        if existing is None:
            existing = Vehicle(**item)
            session.add(existing)
            await session.flush()
        vehicles[item["registration_no"]] = existing
    return vehicles


async def seed_experiences(session: AsyncSession) -> dict[ExperienceCode, Experience]:
    """Idempotently seed the three Vista Dome tourism experiences."""
    defaults = [
        {
            "code": ExperienceCode.DHOLAVIRA_AM,
            "title": "Dholavira Morning",
            "description": "Morning Vista Dome excursion to Dholavira.",
            "base_price": Decimal("2000.00"),
            "gst_percent": Decimal("5.00"),
            "reporting_time": "09:30",
            "departure_time": "10:00",
            "inclusions": ["Lunch at Evoke Dholavira"],
        },
        {
            "code": ExperienceCode.DHOLAVIRA_PM,
            "title": "Dholavira Afternoon",
            "description": "Afternoon Vista Dome excursion to Dholavira.",
            "base_price": Decimal("1500.00"),
            "gst_percent": Decimal("5.00"),
            "reporting_time": "13:30",
            "departure_time": "14:00",
            "inclusions": ["High Tea at Evoke Dholavira"],
        },
        {
            "code": ExperienceCode.WHITE_RANN_SUNSET,
            "title": "White Rann Sunset",
            "description": "Evening Vista Dome excursion to the White Rann for sunset.",
            "base_price": Decimal("450.00"),
            "gst_percent": Decimal("5.00"),
            "reporting_time": "Evening",
            "departure_time": "Evening",
            "inclusions": [],
        },
    ]
    experiences: dict[ExperienceCode, Experience] = {}
    for item in defaults:
        stmt = select(Experience).where(Experience.code == item["code"])
        existing = (await session.execute(stmt)).scalar_one_or_none()
        if existing is None:
            existing = Experience(**item)
            session.add(existing)
            await session.flush()
        experiences[item["code"]] = existing
    return experiences


async def seed_trip_schedules(
    session: AsyncSession,
    vehicles: dict[str, Vehicle],
    experiences: dict[ExperienceCode, Experience],
    start_date: date,
    end_date: date,
) -> None:
    """Idempotently seed daily trip schedules from start_date through end_date."""
    bus_1 = vehicles["GJ18ZT5255"]
    bus_2 = vehicles["GJ18ZT5231"]

    assignments = [
        (experiences[ExperienceCode.DHOLAVIRA_AM].id, bus_1.id),
        (experiences[ExperienceCode.WHITE_RANN_SUNSET].id, bus_1.id),
        (experiences[ExperienceCode.DHOLAVIRA_PM].id, bus_2.id),
    ]

    rows = []
    current = start_date
    while current <= end_date:
        for experience_id, vehicle_id in assignments:
            rows.append(
                {
                    "trip_date": current,
                    "experience_id": experience_id,
                    "vehicle_id": vehicle_id,
                    "status": TripStatus.OPEN,
                    "booked_count": 0,
                }
            )
        current += timedelta(days=1)

    if rows:
        stmt = (
            pg_insert(TripSchedule)
            .values(rows)
            .on_conflict_do_nothing(constraint="uq_trip_schedules_date_exp_vehicle")
        )
        await session.execute(stmt)


async def seed_initial_super_admin(session: AsyncSession) -> Admin:
    """Idempotently seed the initial SUPER_ADMIN account from environment settings."""
    settings = get_settings()
    stmt = select(Admin).where(Admin.email == settings.INITIAL_ADMIN_EMAIL)
    existing = (await session.execute(stmt)).scalar_one_or_none()
    if existing is None:
        existing = Admin(
            full_name=settings.INITIAL_ADMIN_NAME,
            email=settings.INITIAL_ADMIN_EMAIL,
            password_hash=password_hasher.hash(settings.INITIAL_ADMIN_PASSWORD),
            role=AdminRole.SUPER_ADMIN,
            is_active=True,
        )
        session.add(existing)
        await session.flush()
    return existing


async def run_seed() -> None:
    """Run all idempotent database seeds inside a single transaction."""
    settings = get_settings()
    today = date.today()
    async with AsyncSessionLocal() as session, session.begin():
        vehicles = await seed_vehicles(session)
        experiences = await seed_experiences(session)
        await seed_trip_schedules(
            session=session,
            vehicles=vehicles,
            experiences=experiences,
            start_date=today,
            end_date=settings.BOOKING_END_DATE,
        )
        await seed_initial_super_admin(session)


if __name__ == "__main__":
    asyncio.run(run_seed())
