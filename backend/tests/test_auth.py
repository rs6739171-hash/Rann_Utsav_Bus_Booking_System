import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import Admin, AdminRole


class _ScalarResult:
    def __init__(self, value: object | None) -> None:
        self._value = value

    def scalar_one_or_none(self) -> object | None:
        return self._value


class FakeAdminDB:
    """In-memory async SQLAlchemy session stub for Admin auth tests."""

    def __init__(self) -> None:
        self.admins: list[Admin] = []

    async def execute(self, stmt: object) -> _ScalarResult:
        sql = str(stmt)
        where_clause = sql.split("WHERE", 1)[1] if "WHERE" in sql else ""
        params = stmt.compile().params  # type: ignore[attr-defined]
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


@pytest.fixture()
def admin_auth_env() -> FakeAdminDB:
    fake_db = FakeAdminDB()

    async def override_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_db
    yield fake_db
    app.dependency_overrides.clear()


def test_admin_login_refresh_and_me(admin_auth_env: FakeAdminDB) -> None:
    admin = Admin(
        id=10,
        full_name="Travel Desk Lead",
        email="desk@lallooji.com",
        password_hash=hash_password("SuperSecret#2026"),
        role=AdminRole.TRAVEL_DESK,
        is_active=True,
    )
    admin_auth_env.admins.append(admin)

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


def test_get_current_admin_rejects_non_admin_token(admin_auth_env: FakeAdminDB) -> None:
    token = create_access_token(subject="1", role="GUEST")
    with TestClient(app) as client:
        resp = client.get(
            "/api/v1/auth/admin/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403


def test_guest_auth_routes_removed() -> None:
    paths = [getattr(route, "path", "") for route in app.routes]
    assert not any("/auth/guest" in p for p in paths)
