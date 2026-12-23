from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import create_access_token
from app.main import app
from app.models import (
    AdminRole,
    Booking,
    BookingSeat,
    BookingStatus,
    Experience,
    ExperienceCode,
    Guest,
    Payment,
    SeatStatus,
    TripSchedule,
    TripStatus,
    Vehicle,
    VehicleType,
)
from app.services import razorpay_service


class _Result:
    def __init__(self, items: list[object]) -> None:
        self._items = items

    def scalar_one_or_none(self) -> object | None:
        return self._items[0] if self._items else None

    def scalar_one(self) -> object:
        return self._items[0]

    def scalars(self) -> "_Result":
        return self

    def all(self) -> list[object]:
        return list(self._items)


class BookingFakeDB:
    """In-memory async SQLAlchemy session double for availability and seat locking tests."""

    def __init__(self) -> None:
        self.guests: list[Guest] = [
            Guest(
                id=1,
                full_name="Aarav Patel",
                email="aarav@example.com",
                phone="9876543210",
                room_number="T-105",
                is_verified=True,
                created_at=datetime.now(UTC),
            )
        ]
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
        self.vehicles: list[Vehicle] = [
            Vehicle(
                id=1,
                vehicle_type=VehicleType.BUS,
                registration_no="GJ18ZT5255",
                name="Vista Dome Bus 1",
                total_seats=3,
                seat_numbers=["1", "2", "3"],
                layout_config={"pattern": "2+1"},
                is_active=True,
            ),
            Vehicle(
                id=2,
                vehicle_type=VehicleType.TEMPO_TRAVELLER,
                registration_no="GJ18TT1212",
                name="Extra Tempo",
                total_seats=2,
                seat_numbers=["1", "2"],
                layout_config={"pattern": "2+1"},
                is_active=True,
            ),
        ]
        self.schedules: list[TripSchedule] = []
        self.bookings: list[Booking] = []
        self.booking_seats: list[BookingSeat] = []
        self.payments: list[Payment] = []
        self._next_id = 100

    async def execute(self, stmt: object) -> _Result:
        sql = str(stmt)
        where_clause = sql.split("WHERE", 1)[1] if "WHERE" in sql else ""
        params = stmt.compile().params  # type: ignore[attr-defined]

        if "FROM guests" in sql:
            gid = next(iter(params.values()))
            return _Result([g for g in self.guests if g.id == gid])

        if "FROM experiences" in sql:
            if "experiences.code =" in where_clause:
                code = next(iter(params.values()))
                return _Result([e for e in self.experiences if e.code == code])
            if "experiences.id =" in where_clause:
                eid = next(iter(params.values()))
                return _Result([e for e in self.experiences if e.id == eid])

        if "FROM vehicles" in sql:
            vid = next(iter(params.values()))
            return _Result([v for v in self.vehicles if v.id == vid])

        if "FROM trip_schedules JOIN vehicles" in sql:
            if "SELECT DISTINCT trip_schedules.trip_date" in sql:
                vals = list(params.values())
                exp_id, after_date, end_date = vals[0], vals[1], vals[2]
                open_dates: list[date] = []
                for s in sorted(self.schedules, key=lambda x: x.trip_date):
                    v = next(v for v in self.vehicles if v.id == s.vehicle_id)
                    if (
                        s.experience_id == exp_id
                        and after_date < s.trip_date <= end_date
                        and s.status == TripStatus.OPEN
                        and v.is_active
                        and s.booked_count < v.total_seats
                        and s.trip_date not in open_dates
                    ):
                        open_dates.append(s.trip_date)
                return _Result(open_dates[:5])

            vals = list(params.values())
            t_date, exp_id = vals[0], vals[1]
            joined = []
            for s in sorted(self.schedules, key=lambda x: x.id):
                v = next(v for v in self.vehicles if v.id == s.vehicle_id)
                if (
                    s.trip_date == t_date
                    and s.experience_id == exp_id
                    and s.status != TripStatus.CANCELLED
                    and v.is_active
                ):
                    joined.append((s, v))
            return _Result(joined)

        if "FROM trip_schedules" in sql:
            sid = next(iter(params.values()))
            return _Result([s for s in self.schedules if s.id == sid])

        if "FROM booking_seats" in sql:
            vals = list(params.values())
            sched_id = vals[0]
            if "booking_seats.seat_number IN" in where_clause:
                seat_filter = set(vals[1])
                taken = [
                    bs.seat_number
                    for bs in self.booking_seats
                    if bs.schedule_id == sched_id
                    and bs.seat_number in seat_filter
                    and bs.status in {SeatStatus.LOCKED, SeatStatus.CONFIRMED}
                ]
                return _Result(taken)
            rows = [
                bs
                for bs in self.booking_seats
                if bs.schedule_id == sched_id
                and bs.status in {SeatStatus.LOCKED, SeatStatus.CONFIRMED}
            ]
            return _Result(rows)

        return _Result([])

    def add(self, obj: object) -> None:
        if isinstance(obj, Booking) and getattr(obj, "id", None) is None:
            obj.id = self._next_id
            obj.created_at = datetime.now(UTC)
            self._next_id += 1
            self.bookings.append(obj)
        elif isinstance(obj, BookingSeat) and getattr(obj, "id", None) is None:
            obj.id = self._next_id
            self._next_id += 1
            self.booking_seats.append(obj)
        elif isinstance(obj, Payment) and getattr(obj, "id", None) is None:
            obj.id = self._next_id
            self._next_id += 1
            self.payments.append(obj)

    async def flush(self) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None

    async def refresh(self, obj: object) -> None:
        return None


@pytest.fixture()
def booking_env(monkeypatch: pytest.MonkeyPatch) -> tuple[BookingFakeDB, dict[str, str]]:
    fake_db = BookingFakeDB()

    class FakeOrderAPI:
        def create(self, data: dict[str, object]) -> dict[str, object]:
            return {"id": "order_test_12345", "amount": data["amount"], "currency": "INR"}

    class FakeRazorpayClient:
        order = FakeOrderAPI()

    monkeypatch.setattr(razorpay_service, "get_razorpay_client", lambda: FakeRazorpayClient())

    async def override_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_db
    guest_token = create_access_token(subject="1", role="GUEST")
    headers = {"Authorization": f"Bearer {guest_token}"}
    yield fake_db, headers
    app.dependency_overrides.clear()


def test_availability_rejects_past_and_post_season_dates(
    booking_env: tuple[BookingFakeDB, dict[str, str]],
) -> None:
    yesterday = date.today() - timedelta(days=1)
    with TestClient(app) as client:
        past = client.get(
            f"/api/v1/availability?trip_date={yesterday.isoformat()}&experience_code=DHOLAVIRA_AM"
        )
        assert past.status_code == 400

        after_end = client.get(
            "/api/v1/availability?trip_date=2027-03-01&experience_code=DHOLAVIRA_AM"
        )
        assert after_end.status_code == 400


def test_availability_aggregates_multiple_vehicles_and_seat_statuses(
    booking_env: tuple[BookingFakeDB, dict[str, str]],
) -> None:
    fake_db, _ = booking_env
    target_date = date.today() + timedelta(days=2)

    fake_db.schedules.extend(
        [
            TripSchedule(
                id=10,
                trip_date=target_date,
                experience_id=1,
                vehicle_id=1,
                status=TripStatus.OPEN,
                booked_count=1,
            ),
            TripSchedule(
                id=11,
                trip_date=target_date,
                experience_id=1,
                vehicle_id=2,
                status=TripStatus.OPEN,
                booked_count=0,
            ),
        ]
    )
    fake_db.booking_seats.extend(
        [
            BookingSeat(
                id=1,
                schedule_id=10,
                booking_id=1,
                seat_number="1",
                status=SeatStatus.CONFIRMED,
            ),
            BookingSeat(
                id=2,
                schedule_id=10,
                booking_id=2,
                seat_number="2",
                status=SeatStatus.LOCKED,
            ),
        ]
    )

    with TestClient(app) as client:
        resp = client.get(
            f"/api/v1/availability?trip_date={target_date.isoformat()}&experience_code=DHOLAVIRA_AM"
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "AVAILABLE"
    assert data["total_remaining_seats"] == 3  # 1 left on Bus + 2 on Extra Tempo
    assert len(data["schedules"]) == 2
    assert data["schedules"][0]["seat_map"] == [
        {"seat_number": "1", "status": "BOOKED"},
        {"seat_number": "2", "status": "LOCKED"},
        {"seat_number": "3", "status": "AVAILABLE"},
    ]
    assert Decimal(data["pricing"]["base_price"]) == Decimal("2000.00")
    assert Decimal(data["pricing"]["gst_amount"]) == Decimal("100.00")
    assert Decimal(data["pricing"]["total_per_seat"]) == Decimal("2100.00")


def test_availability_sold_out_returns_next_available_dates(
    booking_env: tuple[BookingFakeDB, dict[str, str]],
) -> None:
    fake_db, _ = booking_env
    sold_out_date = date.today() + timedelta(days=1)

    fake_db.schedules.append(
        TripSchedule(
            id=20,
            trip_date=sold_out_date,
            experience_id=1,
            vehicle_id=2,
            status=TripStatus.SOLD_OUT,
            booked_count=2,
        )
    )
    fake_db.booking_seats.extend(
        [
            BookingSeat(id=1, schedule_id=20, booking_id=1, seat_number="1", status=SeatStatus.CONFIRMED),
            BookingSeat(id=2, schedule_id=20, booking_id=1, seat_number="2", status=SeatStatus.CONFIRMED),
        ]
    )
    # Add 6 upcoming open dates (should return at most 5)
    for offset in range(2, 8):
        fake_db.schedules.append(
            TripSchedule(
                id=20 + offset,
                trip_date=sold_out_date + timedelta(days=offset),
                experience_id=1,
                vehicle_id=1,
                status=TripStatus.OPEN,
                booked_count=0,
            )
        )

    with TestClient(app) as client:
        resp = client.get(
            f"/api/v1/availability?trip_date={sold_out_date.isoformat()}&experience_code=DHOLAVIRA_AM"
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "SOLD_OUT"
    assert (
        data["message"]
        == "No seats available for the given date. You can book for another available date valid till 28th Feb."
    )
    assert data["total_remaining_seats"] == 0
    assert len(data["next_available_dates"]) == 5


def test_lock_seats_validation_conflict_and_success(
    booking_env: tuple[BookingFakeDB, dict[str, str]],
) -> None:
    fake_db, headers = booking_env
    trip_day = date.today() + timedelta(days=3)
    fake_db.schedules.append(
        TripSchedule(
            id=30,
            trip_date=trip_day,
            experience_id=1,
            vehicle_id=1,
            status=TripStatus.OPEN,
            booked_count=0,
        )
    )

    with TestClient(app) as client:
        # Admin token strictly rejected
        admin_token = create_access_token(subject="1", role=AdminRole.SUPER_ADMIN.value)
        admin_resp = client.post(
            "/api/v1/bookings/lock",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={
                "schedule_id": 30,
                "seat_numbers": ["1"],
                "passenger_names": ["Aarav"],
                "non_refundable_accepted": True,
            },
        )
        assert admin_resp.status_code == 403

        # non_refundable_accepted=False -> 400
        no_accept = client.post(
            "/api/v1/bookings/lock",
            headers=headers,
            json={
                "schedule_id": 30,
                "seat_numbers": ["1"],
                "passenger_names": ["Aarav"],
                "non_refundable_accepted": False,
            },
        )
        assert no_accept.status_code == 400

        # Invalid seat number -> 400
        bad_seat = client.post(
            "/api/v1/bookings/lock",
            headers=headers,
            json={
                "schedule_id": 30,
                "seat_numbers": ["99"],
                "passenger_names": ["Aarav"],
                "non_refundable_accepted": True,
            },
        )
        assert bad_seat.status_code == 400

        # Valid lock for 2 seats
        ok = client.post(
            "/api/v1/bookings/lock",
            headers=headers,
            json={
                "schedule_id": 30,
                "seat_numbers": ["1", "2"],
                "passenger_names": ["Aarav Patel", "Diya Patel"],
                "non_refundable_accepted": True,
            },
        )
        assert ok.status_code == 201
        body = ok.json()
        assert body["booking_ref"].startswith("LJS-")
        assert body["razorpay_order_id"] == "order_test_12345"
        assert body["amount_paise"] == 420000
        assert body["razorpay_key_id"]
        assert body["status"] == BookingStatus.PENDING_PAYMENT.value
        assert body["seat_count"] == 2
        assert Decimal(body["base_amount"]) == Decimal("4000.00")
        assert Decimal(body["gst_amount"]) == Decimal("200.00")
        assert Decimal(body["total_amount"]) == Decimal("4200.00")
        assert len(body["seats"]) == 2
        assert all(s["status"] == SeatStatus.LOCKED.value for s in body["seats"])

        # Attempting to lock an already locked seat -> 409 Conflict
        conflict = client.post(
            "/api/v1/bookings/lock",
            headers=headers,
            json={
                "schedule_id": 30,
                "seat_numbers": ["2"],
                "passenger_names": ["Another Guest"],
                "non_refundable_accepted": True,
            },
        )
        assert conflict.status_code == 409


def test_generate_ticket_pdf_produces_valid_pdf() -> None:
    from app.services.ticket_service import generate_ticket_pdf

    pdf_bytes = generate_ticket_pdf(
        booking_ref="LJS-20261225-ABCD",
        guest_name="Aarav Patel",
        guest_phone="9876543210",
        room_number="T-105",
        experience_title="Dholavira Morning",
        trip_date="2026-12-25",
        reporting_time="09:30",
        departure_time="10:00",
        vehicle_name="Vista Dome Bus 1",
        registration_no="GJ18ZT5255",
        seats=["1", "2"],
        total_amount="4200.00",
    )
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 1000
