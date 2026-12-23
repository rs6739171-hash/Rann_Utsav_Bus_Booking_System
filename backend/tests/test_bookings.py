import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import create_access_token
from app.main import app
from app.models import (
    Admin,
    AdminRole,
    Booking,
    BookingSeat,
    BookingStatus,
    Experience,
    ExperienceCode,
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

    def one_or_none(self) -> object | None:
        return self._items[0] if self._items else None

    def scalar_one(self) -> object:
        return self._items[0]

    def scalars(self) -> "_Result":
        return self

    def all(self) -> list[object]:
        return list(self._items)


class BookingFakeDB:
    """In-memory async SQLAlchemy session double for public availability, lock, lookup, & ticket."""

    def __init__(self) -> None:
        self.admins: list[Admin] = [
            Admin(
                id=1,
                full_name="Super Admin",
                email="admin@lallooji.com",
                password_hash="hash",
                role=AdminRole.SUPER_ADMIN,
                is_active=True,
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

        if "FROM admins" in sql:
            aid = next((v for v in params.values() if isinstance(v, int)), None)
            return _Result([a for a in self.admins if a.id == aid and a.is_active])

        if "FROM bookings JOIN trip_schedules" in sql:
            vals = list(params.values())
            ref = vals[0]
            if "bookings.guest_email" in where_clause:
                email_or_phone = str(vals[1]).lower()
                matched = [
                    b
                    for b in self.bookings
                    if b.booking_ref == ref
                    and (b.guest_email.lower() == email_or_phone or b.guest_phone == str(vals[2]))
                ]
            else:
                matched = [b for b in self.bookings if b.booking_ref == ref]
            rows = [
                (
                    b,
                    next(s for s in self.schedules if s.id == b.schedule_id),
                    self.experiences[0],
                    next(
                        v
                        for v in self.vehicles
                        if v.id == next(s for s in self.schedules if s.id == b.schedule_id).vehicle_id
                    ),
                )
                for b in matched
            ]
            return _Result(rows)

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
            if "booking_seats.booking_id =" in where_clause:
                bid = vals[0]
                return _Result([bs.seat_number for bs in self.booking_seats if bs.booking_id == bid])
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
def booking_env(monkeypatch: pytest.MonkeyPatch) -> BookingFakeDB:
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
    yield fake_db
    app.dependency_overrides.clear()


def test_availability_rejects_past_and_post_season_dates(booking_env: BookingFakeDB) -> None:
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
    booking_env: BookingFakeDB,
) -> None:
    target_date = date.today() + timedelta(days=2)

    booking_env.schedules.extend(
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
    booking_env.booking_seats.extend(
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
    assert data["total_remaining_seats"] == 3
    assert len(data["schedules"]) == 2
    assert Decimal(data["pricing"]["total_per_seat"]) == Decimal("2100.00")


def test_availability_sold_out_returns_next_available_dates(
    booking_env: BookingFakeDB,
) -> None:
    sold_out_date = date.today() + timedelta(days=1)

    booking_env.schedules.append(
        TripSchedule(
            id=20,
            trip_date=sold_out_date,
            experience_id=1,
            vehicle_id=2,
            status=TripStatus.SOLD_OUT,
            booked_count=2,
        )
    )
    booking_env.booking_seats.extend(
        [
            BookingSeat(id=1, schedule_id=20, booking_id=1, seat_number="1", status=SeatStatus.CONFIRMED),
            BookingSeat(id=2, schedule_id=20, booking_id=1, seat_number="2", status=SeatStatus.CONFIRMED),
        ]
    )
    for offset in range(2, 8):
        booking_env.schedules.append(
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
    assert len(data["next_available_dates"]) == 5


def test_public_lock_seats_lookup_and_ticket_authorization(
    booking_env: BookingFakeDB,
) -> None:
    trip_day = date.today() + timedelta(days=3)
    booking_env.schedules.append(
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
        # pax_count mismatch -> 400
        mismatch = client.post(
            "/api/v1/bookings/lock",
            json={
                "schedule_id": 30,
                "guest_email": "aarav@example.com",
                "guest_phone": "9876543210",
                "guest_name": "Aarav Patel",
                "guest_age": 28,
                "pax_count": 2,
                "selected_seats": ["1"],
                "non_refundable_accepted": True,
            },
        )
        assert mismatch.status_code == 400

        # Public unauthenticated lock succeeds
        ok = client.post(
            "/api/v1/bookings/lock",
            json={
                "schedule_id": 30,
                "guest_email": "aarav@example.com",
                "guest_phone": "9876543210",
                "guest_name": "Aarav Patel",
                "guest_age": 28,
                "pax_count": 2,
                "selected_seats": ["1", "2"],
                "non_refundable_accepted": True,
            },
        )
        assert ok.status_code == 201
        body = ok.json()
        assert body["booking_ref"].startswith("LJS-")
        assert body["ticket_token"]
        assert body["pax_count"] == 2
        assert body["razorpay_order_id"] == "order_test_12345"
        assert body["amount_paise"] == 420000

        # Lookup by booking_ref + phone and booking_ref + email
        by_phone = client.get(
            f"/api/v1/bookings/lookup?booking_ref={body['booking_ref']}&contact=9876543210"
        )
        assert by_phone.status_code == 200
        assert by_phone.json()["ticket_token"] == body["ticket_token"]

        by_email = client.get(
            f"/api/v1/bookings/lookup?booking_ref={body['booking_ref']}&contact=AARAV@EXAMPLE.COM"
        )
        assert by_email.status_code == 200

        # Mark booking confirmed to test ticket PDF authorization
        booking_env.bookings[0].status = BookingStatus.CONFIRMED

        # Missing/wrong token -> 403
        no_tok = client.get(f"/api/v1/bookings/{body['booking_ref']}/ticket")
        assert no_tok.status_code == 403
        bad_tok = client.get(
            f"/api/v1/bookings/{body['booking_ref']}/ticket?token={uuid.uuid4()}"
        )
        assert bad_tok.status_code == 403

        # Valid ticket_token -> 200 PDF
        ok_pdf = client.get(
            f"/api/v1/bookings/{body['booking_ref']}/ticket?token={body['ticket_token']}"
        )
        assert ok_pdf.status_code == 200
        assert ok_pdf.content.startswith(b"%PDF")

        # Valid Admin Bearer token -> 200 PDF
        admin_token = create_access_token(subject="1", role=AdminRole.SUPER_ADMIN.value)
        admin_pdf = client.get(
            f"/api/v1/bookings/{body['booking_ref']}/ticket",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert admin_pdf.status_code == 200
        assert admin_pdf.content.startswith(b"%PDF")
