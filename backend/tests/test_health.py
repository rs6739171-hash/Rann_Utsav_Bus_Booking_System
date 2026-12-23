from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app


def test_settings_defaults() -> None:
    settings = get_settings()
    assert settings.AWS_REGION == "ap-south-1"
    assert settings.BOOKING_END_DATE == date(2027, 2, 28)


def test_api_v1_meta() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/meta")
    assert response.status_code == 200
    body = response.json()
    assert body["booking_end_date"] == "2027-02-28"
    assert "Lallooji & Sons" in body["platform"]


def test_health_healthy(monkeypatch: pytest.MonkeyPatch) -> None:
    async def ok() -> bool:
        return True

    monkeypatch.setattr("app.main.check_db_connection", ok)
    monkeypatch.setattr("app.main.check_redis_connection", ok)

    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "checks": {"database": "ok", "redis": "ok"},
    }


def test_health_degraded(monkeypatch: pytest.MonkeyPatch) -> None:
    async def ok() -> bool:
        return True

    async def fail() -> bool:
        return False

    monkeypatch.setattr("app.main.check_db_connection", ok)
    monkeypatch.setattr("app.main.check_redis_connection", fail)

    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {
        "status": "degraded",
        "checks": {"database": "ok", "redis": "error"},
    }
