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
    Booking,
    BookingSeat,
    BookingStatus,
    Experience,
    ExperienceCode,
    Guest,
    Payment,
    PaymentStatus,
    Refund,
    RefundMode,
    RefundStatus,
    SeatStatus,
    TripSchedule,
    TripStatus,
    Vehicle,
    VehicleType,
)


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


class AdminOpsFakeDB:
    """In-memory async SQLAlchemy session double for admin ops & report tests."""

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
                total_seats=23,
                seat_numbers=[str(i) for i in range(1, 24)],
                is_active=True,
            )
        ]
        self.schedules: list[TripSchedule] = [
            TripSchedule(
                id=10,
                trip_date=date.today(),
                experience_id=1,
                vehicle_id=1,
                status=TripStatus.OPEN,
                booked_count=2,
            )
        ]
        self.bookings: list[Booking] = [
            Booking(
                id=50,
                booking_ref="LJS-20261223-1111",
                guest_id=1,
                schedule_id=10,
                room_number_snapshot="T-105",
                seat_count=2,
                base_amount=Decimal("4000.00"),
                gst_amount=Decimal("200.00"),
                total_amount=Decimal("4200.00"),
                non_refundable_accepted=True,
                status=BookingStatus.CONFIRMED,
                created_at=datetime.now(UTC),
            )
        ]
        self.booking_seats: list[BookingSeat] = [
            BookingSeat(id=1, schedule_id=10, booking_id=50, seat_number="1", status=SeatStatus.CONFIRMED),
            BookingSeat(id=2, schedule_id=10, booking_id=50, seat_number="2", status=SeatStatus.CONFIRMED),
        ]
        self.payments: list[Payment] = [
            Payment(
                id=1,
                booking_id=50,
                razorpay_order_id="order_111",
                razorpay_payment_id="pay_111",
                amount=Decimal("4200.00"),
                status=PaymentStatus.CAPTURED,
            )
        ]
        self.refunds: list[Refund] = []
        self.audit_logs: list[AuditLog] = []
        self._next_id = 200

    async def execute(self, stmt: object) -> _Result:
        sql = str(stmt)
        params = stmt.compile().params  # type: ignore[attr-defined]

        if "FROM admins" in sql:
            aid = next((v for v in params.values() if isinstance(v, int)), None)
            return _Result([a for a in self.admins if a.id == aid and a.is_active])

        if "FROM bookings JOIN guests" in sql:
            rows = [
                (
                    b,
                    self.guests[0],
                    self.schedules[0],
                    self.experiences[0],
                    self.vehicles[0],
                )
                for b in self.bookings
            ]
            return _Result(rows)

        if "FROM bookings" in sql:
            if "sum(bookings.seat_count)" in sql:
                return _Result([sum(b.seat_count for b in self.bookings if b.status == BookingStatus.CONFIRMED)])
            if "sum(bookings.total_amount)" in sql:
                return _Result([sum((b.total_amount for b in self.bookings if b.status == BookingStatus.CONFIRMED), Decimal("0.00"))])
            if "count(bookings.id)" in sql:
                return _Result([sum(1 for b in self.bookings if b.status == BookingStatus.PENDING_PAYMENT)])
            bid = next(iter(params.values()))
            return _Result([b for b in self.bookings if b.id == bid])

        if "FROM refunds" in sql:
            mode = next((v for v in params.values() if isinstance(v, RefundMode)), None)
            return _Result([sum((r.amount for r in self.refunds if r.refund_mode == mode), Decimal("0.00"))])

        if "FROM trip_schedules JOIN experiences" in sql:
            return _Result([(self.schedules[0], self.experiences[0], self.vehicles[0])])

        if "FROM trip_schedules" in sql:
            sid = next(iter(params.values()))
            return _Result([s for s in self.schedules if s.id == sid])

        if "FROM booking_seats" in sql:
            bid = next(iter(params.values()))
            if "SELECT booking_seats.seat_number" in sql:
                return _Result([s.seat_number for s in self.booking_seats if s.booking_id == bid])
            return _Result([s for s in self.booking_seats if s.booking_id == bid])

        if "FROM payments" in sql:
            bid = next(iter(params.values()))
            return _Result([p for p in self.payments if p.booking_id == bid and p.status == PaymentStatus.CAPTURED])

        return _Result([])

    def add(self, obj: object) -> None:
        if isinstance(obj, Refund) and getattr(obj, "id", None) is None:
            obj.id = self._next_id
            obj.created_at = datetime.now(UTC)
            self._next_id += 1
            self.refunds.append(obj)
        elif isinstance(obj, AuditLog):
            obj.id = self._next_id
            obj.created_at = datetime.now(UTC)
            self._next_id += 1
            self.audit_logs.append(obj)

    async def flush(self) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def refresh(self, obj: object) -> None:
        return None


@pytest.fixture()
def admin_ops_env() -> tuple[AdminOpsFakeDB, dict[str, str]]:
    fake_db = AdminOpsFakeDB()

    async def override_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_db
    token = create_access_token(subject="1", role=AdminRole.SUPER_ADMIN.value)
    headers = {"Authorization": f"Bearer {token}"}
    yield fake_db, headers
    app.dependency_overrides.clear()


def test_admin_dashboard_bookings_and_cash_refund(
    admin_ops_env: tuple[AdminOpsFakeDB, dict[str, str]],
) -> None:
    fake_db, headers = admin_ops_env

    with TestClient(app) as client:
        dash = client.get("/api/v1/admin/dashboard", headers=headers)
        assert dash.status_code == 200
        assert dash.json()["todays_confirmed_seats"] == 2
        assert len(dash.json()["occupancy"]) == 1

        rows = client.get("/api/v1/admin/bookings", headers=headers)
        assert rows.status_code == 200
        assert rows.json()[0]["booking_ref"] == "LJS-20261223-1111"

        refund = client.post(
            "/api/v1/admin/bookings/50/cancel-refund",
            headers=headers,
            json={
                "refund_mode": "CASH",
                "amount": 4200.00,
                "reason": "Guest requested desk refund",
                "cash_receipt_no": "DESK-001",
            },
        )
        assert refund.status_code == 200
        assert refund.json()["booking_status"] == BookingStatus.CANCELLED_BY_ADMIN.value
        assert refund.json()["status"] == RefundStatus.PROCESSED.value
        assert fake_db.schedules[0].booked_count == 0
        assert all(s.status == SeatStatus.RELEASED for s in fake_db.booking_seats)


def test_admin_reports_exports(
    admin_ops_env: tuple[AdminOpsFakeDB, dict[str, str]],
) -> None:
    _, headers = admin_ops_env
    today_iso = (date.today() + timedelta(days=0)).isoformat()

    with TestClient(app) as client:
        xlsx = client.get("/api/v1/admin/reports/ledger.xlsx", headers=headers)
        assert xlsx.status_code == 200
        assert xlsx.content.startswith(b"PK")

        csv_resp = client.get("/api/v1/admin/reports/ledger.csv", headers=headers)
        assert csv_resp.status_code == 200
        assert "LJS-20261223-1111" in csv_resp.text

        pdf_resp = client.get(
            f"/api/v1/admin/reports/manifest.pdf?trip_date={today_iso}&experience_code=DHOLAVIRA_AM",
            headers=headers,
        )
        assert pdf_resp.status_code == 200
        assert pdf_resp.content.startswith(b"%PDF")
