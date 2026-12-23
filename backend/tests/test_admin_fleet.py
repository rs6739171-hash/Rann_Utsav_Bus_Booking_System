from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import (
    Admin,
    AdminRole,
    AuditLog,
    BookingSeat,
    Experience,
    ExperienceCode,
    SeatStatus,
    TripSchedule,
    TripStatus,
    Vehicle,
)


class _Result:
    def __init__(self, items: list[object]) -> None:
        self._items = items

    def scalar_one_or_none(self) -> object | None:
        return self._items[0] if self._items else None

    def scalars(self) -> "_Result":
        return self

    def all(self) -> list[object]:
        return list(self._items)


class FleetFakeDB:
    """In-memory async SQLAlchemy session double for fleet management tests."""

    def __init__(self) -> None:
        self.admins: list[Admin] = [
            Admin(
                id=1,
                full_name="Super Admin",
                email="admin@lallooji.com",
                password_hash=hash_password("Pass#123"),
                role=AdminRole.SUPER_ADMIN,
                is_active=True,
            )
        ]
        self.vehicles: list[Vehicle] = []
        self.experiences: list[Experience] = [
            Experience(
                id=1,
                code=ExperienceCode.DHOLAVIRA_AM,
                title="Dholavira Morning",
                base_price=Decimal("2000.00"),
                gst_percent=Decimal("5.00"),
                reporting_time="09:30",
                departure_time="10:00",
                inclusions=["Lunch at Evoke Dholavira"],
            )
        ]
        self.schedules: list[TripSchedule] = []
        self.booking_seats: list[BookingSeat] = []
        self.audit_logs: list[AuditLog] = []
        self._next_id = 100

    async def execute(self, stmt: object) -> _Result:
        sql = str(stmt)
        where_clause = sql.split("WHERE", 1)[1] if "WHERE" in sql else ""
        params = stmt.compile().params  # type: ignore[attr-defined]

        if "FROM admins" in sql:
            aid = next((v for v in params.values() if isinstance(v, int)), None)
            matches = [a for a in self.admins if a.id == aid and a.is_active]
            return _Result(matches)

        if "FROM booking_seats" in sql:
            vid = next((v for v in params.values() if isinstance(v, int)), None)
            today = date.today()
            matching_sched_ids = {
                s.id for s in self.schedules if s.vehicle_id == vid and s.trip_date >= today
            }
            active_seats = [
                bs.seat_number
                for bs in self.booking_seats
                if bs.schedule_id in matching_sched_ids
                and bs.status in {SeatStatus.LOCKED, SeatStatus.CONFIRMED}
            ]
            return _Result(active_seats)

        if "FROM vehicles" in sql:
            if "vehicles.registration_no IN" in where_clause:
                regs = set(next(iter(params.values())))
                return _Result([v.registration_no for v in self.vehicles if v.registration_no in regs])
            if "vehicles.registration_no =" in where_clause:
                reg = next(iter(params.values()))
                return _Result([v for v in self.vehicles if v.registration_no == reg])
            if "vehicles.id =" in where_clause:
                vid = next(iter(params.values()))
                return _Result([v for v in self.vehicles if v.id == vid])
            return _Result(sorted(self.vehicles, key=lambda v: v.id))

        if "FROM experiences" in sql:
            if "experiences.id =" in where_clause:
                eid = next(iter(params.values()))
                return _Result([e for e in self.experiences if e.id == eid])
            if "experiences.code =" in where_clause:
                code = next(iter(params.values()))
                return _Result([e for e in self.experiences if e.code == code])

        if "FROM trip_schedules" in sql:
            vals = list(params.values())
            eid, vid = vals[0], vals[1]
            dates = set(vals[2]) if len(vals) > 2 and isinstance(vals[2], (list, tuple)) else set()
            matches = [
                s
                for s in self.schedules
                if s.experience_id == eid and s.vehicle_id == vid and s.trip_date in dates
            ]
            return _Result(matches)

        return _Result([])

    def add(self, obj: object) -> None:
        now = datetime.now(UTC)
        if isinstance(obj, Vehicle) and getattr(obj, "id", None) is None:
            obj.id = self._next_id
            obj.created_at = now
            obj.updated_at = now
            self._next_id += 1
            self.vehicles.append(obj)
        elif isinstance(obj, TripSchedule) and getattr(obj, "id", None) is None:
            obj.id = self._next_id
            obj.created_at = now
            obj.updated_at = now
            self._next_id += 1
            self.schedules.append(obj)
        elif isinstance(obj, AuditLog):
            obj.id = self._next_id
            obj.created_at = now
            self._next_id += 1
            self.audit_logs.append(obj)

    async def flush(self) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def refresh(self, obj: object) -> None:
        return None


@pytest.fixture()
def fleet_env() -> tuple[FleetFakeDB, dict[str, str]]:
    fake_db = FleetFakeDB()

    async def override_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_db
    token = create_access_token(subject="1", role=AdminRole.SUPER_ADMIN.value)
    headers = {"Authorization": f"Bearer {token}"}
    yield fake_db, headers
    app.dependency_overrides.clear()


def test_add_tempo_car_and_others_and_assign_to_trip_date(
    fleet_env: tuple[FleetFakeDB, dict[str, str]],
) -> None:
    fake_db, headers = fleet_env
    trip_day = date.today() + timedelta(days=5)

    with TestClient(app) as client:
        # 1. Tempo Traveller (12 seats) -> auto-generates 1..12 and 2+1 layout
        tempo = client.post(
            "/api/v1/admin/vehicles",
            headers=headers,
            json={
                "vehicle_type": "TEMPO_TRAVELLER",
                "registration_no": "GJ18TT1212",
                "name": "Vista Tempo Traveller 12",
                "total_seats": 12,
            },
        )
        assert tempo.status_code == 201
        tempo_data = tempo.json()
        assert tempo_data["seat_numbers"] == [str(i) for i in range(1, 13)]
        assert tempo_data["layout_config"]["pattern"] == "2+1"

        # 2. Car (4 seats) -> 2+2 layout
        car = client.post(
            "/api/v1/admin/vehicles",
            headers=headers,
            json={
                "vehicle_type": "CAR",
                "registration_no": "GJ18CR0004",
                "name": "Innova Crysta",
                "total_seats": 4,
                "seat_numbers": ["F1", "M1", "M2", "R1"],
            },
        )
        assert car.status_code == 201
        car_data = car.json()
        assert car_data["layout_config"]["pattern"] == "2+2"
        assert car_data["seat_numbers"] == ["F1", "M1", "M2", "R1"]

        # 3. OTHERS without custom_type_label fails 422; with label succeeds
        bad_other = client.post(
            "/api/v1/admin/vehicles",
            headers=headers,
            json={
                "vehicle_type": "OTHERS",
                "registration_no": "GJ18OT9999",
                "name": "Desert Gypsy",
                "total_seats": 6,
            },
        )
        assert bad_other.status_code == 422

        other = client.post(
            "/api/v1/admin/vehicles",
            headers=headers,
            json={
                "vehicle_type": "OTHERS",
                "custom_type_label": "4x4 Desert Safari",
                "registration_no": "GJ18OT9999",
                "name": "Desert Gypsy",
                "total_seats": 6,
            },
        )
        assert other.status_code == 201
        other_data = other.json()
        assert other_data["custom_type_label"] == "4x4 Desert Safari"
        assert other_data["layout_config"]["pattern"] == "grid"

        # 4. Assign all three to a trip date
        for v_id in (tempo_data["id"], car_data["id"], other_data["id"]):
            assigned = client.post(
                "/api/v1/admin/schedules/assign-vehicle",
                headers=headers,
                json={
                    "vehicle_id": v_id,
                    "experience_id": 1,
                    "trip_date": trip_day.isoformat(),
                },
            )
            assert assigned.status_code == 201
            assert assigned.json()["assigned_count"] == 1
            assert assigned.json()["schedules"][0]["status"] == TripStatus.OPEN.value

        # Audit logs recorded
        assert len(fake_db.audit_logs) == 6


def test_bulk_create_list_patch_and_block_seat_reduction(
    fleet_env: tuple[FleetFakeDB, dict[str, str]],
) -> None:
    fake_db, headers = fleet_env

    with TestClient(app) as client:
        bulk = client.post(
            "/api/v1/admin/vehicles/bulk",
            headers=headers,
            json={
                "vehicles": [
                    {
                        "vehicle_type": "TEMPO_TRAVELLER",
                        "registration_no": "GJ18TT0001",
                        "name": "Tempo A",
                        "total_seats": 12,
                    },
                    {
                        "vehicle_type": "CAR",
                        "registration_no": "GJ18CR0002",
                        "name": "Car B",
                        "total_seats": 4,
                    },
                ]
            },
        )
        assert bulk.status_code == 201
        assert len(bulk.json()) == 2

        listed = client.get("/api/v1/admin/vehicles", headers=headers)
        assert listed.status_code == 200
        assert len(listed.json()) == 2

        tempo_id = bulk.json()[0]["id"]

        # Create future schedule + active booking seat on tempo_id
        future_sched = TripSchedule(
            id=500,
            trip_date=date.today() + timedelta(days=3),
            experience_id=1,
            vehicle_id=tempo_id,
            status=TripStatus.OPEN,
            booked_count=1,
        )
        fake_db.schedules.append(future_sched)
        fake_db.booking_seats.append(
            BookingSeat(
                id=1,
                schedule_id=500,
                booking_id=1,
                seat_number="12",
                status=SeatStatus.CONFIRMED,
            )
        )

        # Seat reduction blocked when active future booking exists
        blocked = client.patch(
            f"/api/v1/admin/vehicles/{tempo_id}",
            headers=headers,
            json={"seat_numbers": [str(i) for i in range(1, 11)]},
        )
        assert blocked.status_code == 409

        # Toggling is_active works
        toggled = client.patch(
            f"/api/v1/admin/vehicles/{tempo_id}",
            headers=headers,
            json={"is_active": False},
        )
        assert toggled.status_code == 200
        assert toggled.json()["is_active"] is False

        # Assigning inactive vehicle is rejected
        assign_inactive = client.post(
            "/api/v1/admin/schedules/assign-vehicle",
            headers=headers,
            json={
                "vehicle_id": tempo_id,
                "experience_id": 1,
                "trip_date": (date.today() + timedelta(days=4)).isoformat(),
            },
        )
        assert assign_inactive.status_code == 400


def test_assign_vehicle_date_range_and_end_date_cap(
    fleet_env: tuple[FleetFakeDB, dict[str, str]],
) -> None:
    _, headers = fleet_env
    with TestClient(app) as client:
        car = client.post(
            "/api/v1/admin/vehicles",
            headers=headers,
            json={
                "vehicle_type": "CAR",
                "registration_no": "GJ18CR0099",
                "name": "Sedan",
                "total_seats": 4,
            },
        )
        car_id = car.json()["id"]

        # Exceeding 2027-02-28 rejected
        too_far = client.post(
            "/api/v1/admin/schedules/assign-vehicle",
            headers=headers,
            json={
                "vehicle_id": car_id,
                "experience_id": 1,
                "start_date": "2027-02-27",
                "end_date": "2027-03-01",
            },
        )
        assert too_far.status_code == 422

        # Valid 3-day range succeeds
        ok_range = client.post(
            "/api/v1/admin/schedules/assign-vehicle",
            headers=headers,
            json={
                "vehicle_id": car_id,
                "experience_id": 1,
                "start_date": "2027-02-26",
                "end_date": "2027-02-28",
            },
        )
        assert ok_range.status_code == 201
        assert ok_range.json()["assigned_count"] == 3


def test_guest_token_rejected_on_fleet_endpoints(
    fleet_env: tuple[FleetFakeDB, dict[str, str]],
) -> None:
    guest_token = create_access_token(subject="99", role="GUEST")
    with TestClient(app) as client:
        resp = client.get(
            "/api/v1/admin/vehicles",
            headers={"Authorization": f"Bearer {guest_token}"},
        )
        assert resp.status_code == 403
