from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.redis import get_redis
from app.core.security import (
    GUEST_COOKIE_NAME,
    create_access_token,
    hash_password,
)
from app.main import app
from app.models import Admin, AdminRole, Guest
from app.services import otp_service


class FakeRedis:
    """Minimal async in-memory Redis double for OTP unit tests."""

    def __init__(self) -> None:
        self.store: dict[str, str] = {}
        self.ttls: dict[str, int] = {}

    async def exists(self, key: str) -> int:
        return 1 if key in self.store else 0

    async def get(self, key: str) -> str | None:
        return self.store.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> bool:
        self.store[key] = str(value)
        if ex is not None:
            self.ttls[key] = ex
        return True

    async def incr(self, key: str) -> int:
        val = int(self.store.get(key, "0")) + 1
        self.store[key] = str(val)
        return val

    async def expire(self, key: str, seconds: int) -> bool:
        self.ttls[key] = seconds
        return True

    async def ttl(self, key: str) -> int:
        return self.ttls.get(key, -1)

    async def delete(self, key: str) -> int:
        removed = 1 if key in self.store else 0
        self.store.pop(key, None)
        self.ttls.pop(key, None)
        return removed


class _ScalarResult:
    def __init__(self, value: object | None) -> None:
        self._value = value

    def scalar_one_or_none(self) -> object | None:
        return self._value


class FakeDB:
    """In-memory async SQLAlchemy session stub for Guest & Admin auth tests."""

    def __init__(self) -> None:
        self.guests: list[Guest] = []
        self.admins: list[Admin] = []
        self._next_id = 1

    async def execute(self, stmt: object) -> _ScalarResult:
        sql = str(stmt)
        where_clause = sql.split("WHERE", 1)[1] if "WHERE" in sql else ""
        params = stmt.compile().params  # type: ignore[attr-defined]
        if "FROM guests" in sql:
            if "guests.phone" in where_clause:
                phone = next(iter(params.values()))
                match = next((g for g in self.guests if g.phone == phone), None)
                return _ScalarResult(match)
            if "guests.id" in where_clause:
                gid = next(iter(params.values()))
                match = next((g for g in self.guests if g.id == gid), None)
                return _ScalarResult(match)
        if "FROM admins" in sql:
            if "admins.email" in where_clause:
                email = next(iter(params.values()))
                match = next((a for a in self.admins if a.email == email), None)
                return _ScalarResult(match)
            if "admins.id" in where_clause:
                aid = next((v for v in params.values() if isinstance(v, int)), None)
                match = next((a for a in self.admins if a.id == aid and a.is_active), None)
                return _ScalarResult(match)
        return _ScalarResult(None)

    def add(self, obj: object) -> None:
        if isinstance(obj, Guest) and getattr(obj, "id", None) is None:
            obj.id = self._next_id
            obj.created_at = datetime.now(UTC)
            self._next_id += 1
            self.guests.append(obj)

    async def commit(self) -> None:
        return None

    async def refresh(self, obj: object) -> None:
        return None


@pytest.fixture()
def auth_env(monkeypatch: pytest.MonkeyPatch) -> tuple[FakeDB, FakeRedis]:
    fake_db = FakeDB()
    fake_redis = FakeRedis()
    monkeypatch.setattr(
        otp_service,
        "get_sms_provider",
        lambda: otp_service.ConsoleSMSProvider(),
    )

    async def override_db():
        yield fake_db

    async def override_redis() -> FakeRedis:
        return fake_redis

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_redis] = override_redis
    yield fake_db, fake_redis
    app.dependency_overrides.clear()


def test_guest_send_otp_validates_indian_phone(auth_env: tuple[FakeDB, FakeRedis]) -> None:
    with TestClient(app) as client:
        bad = client.post(
            "/api/v1/auth/guest/send-otp",
            json={"full_name": "Aarav", "phone": "1234567890"},
        )
        assert bad.status_code == 422

        short = client.post(
            "/api/v1/auth/guest/send-otp",
            json={"full_name": "Aarav", "phone": "98765"},
        )
        assert short.status_code == 422


def test_guest_otp_cooldown_and_hourly_limit(
    auth_env: tuple[FakeDB, FakeRedis],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, fake_redis = auth_env
    monkeypatch.setattr(otp_service, "generate_otp", lambda: "123456")

    with TestClient(app) as client:
        first = client.post(
            "/api/v1/auth/guest/send-otp",
            json={"full_name": "Aarav Patel", "phone": "9876543210", "room_number": "T-101"},
        )
        assert first.status_code == 200
        assert first.json()["expires_in_seconds"] == 300

        # 60s resend cooldown enforced
        second = client.post(
            "/api/v1/auth/guest/send-otp",
            json={"full_name": "Aarav Patel", "phone": "9876543210", "room_number": "T-101"},
        )
        assert second.status_code == 429

        # Clear cooldown repeatedly to test max 5 sends/hour
        for _ in range(4):
            fake_redis.store.pop("otp:cooldown:9876543210", None)
            resp = client.post(
                "/api/v1/auth/guest/send-otp",
                json={"full_name": "Aarav Patel", "phone": "9876543210"},
            )
            assert resp.status_code == 200

        fake_redis.store.pop("otp:cooldown:9876543210", None)
        sixth = client.post(
            "/api/v1/auth/guest/send-otp",
            json={"full_name": "Aarav Patel", "phone": "9876543210"},
        )
        assert sixth.status_code == 429


def test_guest_verify_otp_attempts_upsert_and_me(
    auth_env: tuple[FakeDB, FakeRedis],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fake_db, fake_redis = auth_env
    monkeypatch.setattr(otp_service, "generate_otp", lambda: "654321")

    with TestClient(app) as client:
        client.post(
            "/api/v1/auth/guest/send-otp",
            json={
                "full_name": "Meera Shah",
                "email": "meera@example.com",
                "phone": "9825012345",
                "room_number": "D-12",
            },
        )

        # Wrong OTP attempts (max 3)
        for _ in range(3):
            bad = client.post(
                "/api/v1/auth/guest/verify-otp",
                json={"phone": "9825012345", "otp": "000000"},
            )
            assert bad.status_code == 401

        # OTP should now be invalidated even if correct OTP is sent
        after_max = client.post(
            "/api/v1/auth/guest/verify-otp",
            json={"phone": "9825012345", "otp": "654321"},
        )
        assert after_max.status_code == 401

        # Request fresh OTP with updated room_number and verify
        fake_redis.store.pop("otp:cooldown:9825012345", None)
        client.post(
            "/api/v1/auth/guest/send-otp",
            json={
                "full_name": "Meera Shah",
                "email": "meera@example.com",
                "phone": "9825012345",
                "room_number": "D-24",
            },
        )
        ok = client.post(
            "/api/v1/auth/guest/verify-otp",
            json={"phone": "9825012345", "otp": "654321"},
        )
        assert ok.status_code == 200
        data = ok.json()
        assert data["role"] == "GUEST"
        assert data["guest"]["room_number"] == "D-24"
        assert data["guest"]["is_verified"] is True
        assert GUEST_COOKIE_NAME in ok.cookies

        # /me works via bearer token
        me_bearer = client.get(
            "/api/v1/auth/guest/me",
            headers={"Authorization": f"Bearer {data['access_token']}"},
        )
        assert me_bearer.status_code == 200
        assert me_bearer.json()["phone"] == "9825012345"

        # /me works via HTTP-only cookie set on client
        me_cookie = client.get("/api/v1/auth/guest/me")
        assert me_cookie.status_code == 200

        # Admin endpoint strictly rejects guest token
        admin_rejected = client.get(
            "/api/v1/auth/admin/me",
            headers={"Authorization": f"Bearer {data['access_token']}"},
        )
        assert admin_rejected.status_code == 403


def test_admin_login_refresh_and_strict_role_isolation(
    auth_env: tuple[FakeDB, FakeRedis],
) -> None:
    fake_db, _ = auth_env
    admin = Admin(
        id=10,
        full_name="Travel Desk Lead",
        email="desk@lallooji.com",
        password_hash=hash_password("SuperSecret#2026"),
        role=AdminRole.TRAVEL_DESK,
        is_active=True,
    )
    fake_db.admins.append(admin)

    with TestClient(app) as client:
        wrong = client.post(
            "/api/v1/auth/admin/login",
            json={"email": "desk@lallooji.com", "password": "wrong"},
        )
        assert wrong.status_code == 401

        login = client.post(
            "/api/v1/auth/admin/login",
            json={"email": "desk@lallooji.com", "password": "SuperSecret#2026"},
        )
        assert login.status_code == 200
        tokens = login.json()
        assert tokens["role"] == "TRAVEL_DESK"
        assert tokens["admin"]["email"] == "desk@lallooji.com"

        me = client.get(
            "/api/v1/auth/admin/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        assert me.status_code == 200
        assert me.json()["role"] == "TRAVEL_DESK"

        # Guest endpoint strictly rejects admin token
        guest_rejected = client.get(
            "/api/v1/auth/guest/me",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        assert guest_rejected.status_code == 403

        # Refresh works with refresh_token, rejects access_token
        bad_refresh = client.post(
            "/api/v1/auth/admin/refresh",
            json={"refresh_token": tokens["access_token"]},
        )
        assert bad_refresh.status_code == 401

        refreshed = client.post(
            "/api/v1/auth/admin/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        )
        assert refreshed.status_code == 200
        assert refreshed.json()["role"] == "TRAVEL_DESK"


def test_get_current_admin_rejects_guest_token(auth_env: tuple[FakeDB, FakeRedis]) -> None:
    token = create_access_token(subject="1", role="GUEST")
    with TestClient(app) as client:
        resp = client.get(
            "/api/v1/auth/admin/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403


def test_sms_provider_selection(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        otp_service,
        "get_settings",
        lambda: SimpleNamespace(APP_ENV="local", SMS_API_KEY="k"),
    )
    assert isinstance(otp_service.get_sms_provider(), otp_service.ConsoleSMSProvider)

    monkeypatch.setattr(
        otp_service,
        "get_settings",
        lambda: SimpleNamespace(APP_ENV="production", SMS_API_KEY="msg91-key"),
    )
    assert isinstance(otp_service.get_sms_provider(), otp_service.MSG91SMSProvider)
