import hashlib
import hmac
import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import create_access_token
from app.main import app
from app.models import (
    Booking,
    BookingSeat,
    BookingStatus,
    Guest,
    Payment,
    PaymentStatus,
    SeatStatus,
    TripSchedule,
    TripStatus,
    Vehicle,
    VehicleType,
)
from app.workers.release_expired import release_expired_locks_with_session


class _Result:
    def __init__(self, items: list[object]) -> None:
        self._items = items

    def scalar_one_or_none(self) -> object | None:
        return self._items[0] if self._items else None

    def scalars(self) -> "_Result":
        return self

    def all(self) -> list[object]:
        return list(self._items)


class PaymentFakeDB:
    """In-memory async SQLAlchemy session double for payment, webhook, and expiry tests."""

    def __init__(self) -> None:
        self.guests: list[Guest] = [
            Guest(
                id=1,
                full_name="Aarav Patel",
                email="aarav@example.com",
                phone="9876543210",
                room_number="T-101",
                is_verified=True,
                created_at=datetime.now(UTC),
            )
        ]
        self.vehicles: list[Vehicle] = [
            Vehicle(
                id=1,
                vehicle_type=VehicleType.CAR,
                registration_no="GJ18CR0001",
                name="Sedan",
                total_seats=2,
                seat_numbers=["1", "2"],
                is_active=True,
            )
        ]
        self.schedules: list[TripSchedule] = [
            TripSchedule(
                id=10,
                trip_date=date.today() + timedelta(days=2),
                experience_id=1,
                vehicle_id=1,
                status=TripStatus.OPEN,
                booked_count=0,
            )
        ]
        self.bookings: list[Booking] = []
        self.booking_seats: list[BookingSeat] = []
        self.payments: list[Payment] = []

    async def execute(self, stmt: object) -> _Result:
        sql = str(stmt)
        where_clause = sql.split("WHERE", 1)[1] if "WHERE" in sql else ""
        params = stmt.compile().params  # type: ignore[attr-defined]

        if "FROM guests" in sql:
            gid = next(iter(params.values()))
            return _Result([g for g in self.guests if g.id == gid])

        if "FROM payments" in sql:
            oid = next(iter(params.values()))
            return _Result([p for p in self.payments if p.razorpay_order_id == oid])

        if "FROM bookings" in sql:
            if "bookings.lock_expires_at <" in where_clause:
                now = next(v for v in params.values() if isinstance(v, datetime))
                expired = [
                    b
                    for b in self.bookings
                    if b.status == BookingStatus.PENDING_PAYMENT
                    and b.lock_expires_at is not None
                    and b.lock_expires_at < now
                ]
                return _Result(expired)
            bid = next(iter(params.values()))
            return _Result([b for b in self.bookings if b.id == bid])

        if "FROM booking_seats" in sql:
            vals = list(params.values())
            if "booking_seats.booking_id IN" in where_clause:
                bids = set(vals[0])
                return _Result(
                    [
                        s
                        for s in self.booking_seats
                        if s.booking_id in bids and s.status == SeatStatus.LOCKED
                    ]
                )
            bid = vals[0]
            return _Result([s for s in self.booking_seats if s.booking_id == bid])

        if "FROM trip_schedules" in sql:
            sid = next(iter(params.values()))
            return _Result([s for s in self.schedules if s.id == sid])

        if "FROM vehicles" in sql:
            vid = next(iter(params.values()))
            return _Result([v for v in self.vehicles if v.id == vid])

        return _Result([])

    async def commit(self) -> None:
        return None

    async def refresh(self, obj: object) -> None:
        return None


@pytest.fixture()
def payment_env() -> tuple[PaymentFakeDB, dict[str, str]]:
    fake_db = PaymentFakeDB()
    fake_db.bookings.append(
        Booking(
            id=50,
            booking_ref="LJS-20261225-ABCD",
            guest_id=1,
            schedule_id=10,
            seat_count=2,
            base_amount=Decimal("4000.00"),
            gst_amount=Decimal("200.00"),
            total_amount=Decimal("4200.00"),
            non_refundable_accepted=True,
            status=BookingStatus.PENDING_PAYMENT,
            lock_expires_at=datetime.now(UTC) + timedelta(minutes=10),
        )
    )
    fake_db.booking_seats.extend(
        [
            BookingSeat(
                id=1,
                schedule_id=10,
                booking_id=50,
                seat_number="1",
                status=SeatStatus.LOCKED,
            ),
            BookingSeat(
                id=2,
                schedule_id=10,
                booking_id=50,
                seat_number="2",
                status=SeatStatus.LOCKED,
            ),
        ]
    )
    fake_db.payments.append(
        Payment(
            id=1,
            booking_id=50,
            razorpay_order_id="order_abc123",
            amount=Decimal("4200.00"),
            status=PaymentStatus.CREATED,
        )
    )

    async def override_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_db
    token = create_access_token(subject="1", role="GUEST")
    headers = {"Authorization": f"Bearer {token}"}
    yield fake_db, headers
    app.dependency_overrides.clear()


def _sign_checkout(order_id: str, payment_id: str) -> str:
    secret = get_settings().RAZORPAY_KEY_SECRET.encode("utf-8")
    return hmac.new(secret, f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()


def _sign_webhook(raw_body: bytes) -> str:
    secret = get_settings().RAZORPAY_WEBHOOK_SECRET.encode("utf-8")
    return hmac.new(secret, raw_body, hashlib.sha256).hexdigest()


def test_payment_verify_idempotent_and_sold_out_flip(
    payment_env: tuple[PaymentFakeDB, dict[str, str]],
) -> None:
    fake_db, headers = payment_env
    sig = _sign_checkout("order_abc123", "pay_xyz789")

    with TestClient(app) as client:
        bad = client.post(
            "/api/v1/payments/verify",
            headers=headers,
            json={
                "razorpay_order_id": "order_abc123",
                "razorpay_payment_id": "pay_xyz789",
                "razorpay_signature": "bad_sig",
            },
        )
        assert bad.status_code == 400

        ok = client.post(
            "/api/v1/payments/verify",
            headers=headers,
            json={
                "razorpay_order_id": "order_abc123",
                "razorpay_payment_id": "pay_xyz789",
                "razorpay_signature": sig,
            },
        )
        assert ok.status_code == 200
        assert ok.json()["booking_status"] == BookingStatus.CONFIRMED.value
        assert ok.json()["payment_status"] == PaymentStatus.CAPTURED.value
        assert fake_db.schedules[0].booked_count == 2
        assert fake_db.schedules[0].status == TripStatus.SOLD_OUT
        assert all(s.status == SeatStatus.CONFIRMED for s in fake_db.booking_seats)

        # Idempotent second call does not double-increment booked_count
        again = client.post(
            "/api/v1/payments/verify",
            headers=headers,
            json={
                "razorpay_order_id": "order_abc123",
                "razorpay_payment_id": "pay_xyz789",
                "razorpay_signature": sig,
            },
        )
        assert again.status_code == 200
        assert fake_db.schedules[0].booked_count == 2


def test_webhook_captured_and_failed(
    payment_env: tuple[PaymentFakeDB, dict[str, str]],
) -> None:
    fake_db, _ = payment_env

    failed_payload = json.dumps(
        {
            "event": "payment.failed",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_fail_1",
                        "order_id": "order_abc123",
                        "method": "upi",
                    }
                }
            },
        }
    ).encode("utf-8")

    with TestClient(app) as client:
        bad_sig = client.post(
            "/api/v1/webhooks/razorpay",
            content=failed_payload,
            headers={"X-Razorpay-Signature": "wrong"},
        )
        assert bad_sig.status_code == 400

        ok_fail = client.post(
            "/api/v1/webhooks/razorpay",
            content=failed_payload,
            headers={"X-Razorpay-Signature": _sign_webhook(failed_payload)},
        )
        assert ok_fail.status_code == 200
        assert fake_db.payments[0].status == PaymentStatus.FAILED
        assert fake_db.bookings[0].status == BookingStatus.EXPIRED
        assert all(s.status == SeatStatus.RELEASED for s in fake_db.booking_seats)


@pytest.mark.asyncio
async def test_release_expired_locks_worker() -> None:
    fake_db = PaymentFakeDB()
    fake_db.bookings.extend(
        [
            Booking(
                id=101,
                booking_ref="LJS-EXPIRED-0001",
                guest_id=1,
                schedule_id=10,
                seat_count=1,
                base_amount=Decimal("2000.00"),
                gst_amount=Decimal("100.00"),
                total_amount=Decimal("2100.00"),
                non_refundable_accepted=True,
                status=BookingStatus.PENDING_PAYMENT,
                lock_expires_at=datetime.now(UTC) - timedelta(minutes=1),
            ),
            Booking(
                id=102,
                booking_ref="LJS-ACTIVE-0002",
                guest_id=1,
                schedule_id=10,
                seat_count=1,
                base_amount=Decimal("2000.00"),
                gst_amount=Decimal("100.00"),
                total_amount=Decimal("2100.00"),
                non_refundable_accepted=True,
                status=BookingStatus.PENDING_PAYMENT,
                lock_expires_at=datetime.now(UTC) + timedelta(minutes=5),
            ),
        ]
    )
    fake_db.booking_seats.extend(
        [
            BookingSeat(id=1, schedule_id=10, booking_id=101, seat_number="1", status=SeatStatus.LOCKED),
            BookingSeat(id=2, schedule_id=10, booking_id=102, seat_number="2", status=SeatStatus.LOCKED),
        ]
    )

    released_count = await release_expired_locks_with_session(fake_db)  # type: ignore[arg-type]
    assert released_count == 1
    assert fake_db.bookings[0].status == BookingStatus.EXPIRED
    assert fake_db.booking_seats[0].status == SeatStatus.RELEASED
    assert fake_db.bookings[1].status == BookingStatus.PENDING_PAYMENT
    assert fake_db.booking_seats[1].status == SeatStatus.LOCKED


def test_no_guest_cancellation_endpoint_exists() -> None:
    paths = [getattr(route, "path", "") for route in app.routes]
    assert not any("cancel" in p.lower() for p in paths)
