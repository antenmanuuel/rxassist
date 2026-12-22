import asyncio
import logging

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from rxassist_api import health
from rxassist_api.dependencies import get_engine
from rxassist_api.main import create_app
from rxassist_api.version import VERSION
from rxassist_core.config import Settings, get_settings


def test_health_stays_ok_when_the_database_is_down() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": VERSION, "environment": "test"}


def test_ready_reports_an_unreachable_database_without_leaking_details(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING), TestClient(create_app()) as client:
        response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"database": "unreachable", "word_search": "unavailable", "cache": "unavailable"},
        "cache_use": None,
    }
    assert "readiness check failed" in caplog.text
    assert "not-a-real-password" not in response.text + caplog.text


def test_ready_gives_up_when_the_database_hangs(monkeypatch: pytest.MonkeyPatch) -> None:
    class HangingEngine:
        def connect(self) -> "HangingEngine":
            return self

        async def __aenter__(self) -> None:
            await asyncio.sleep(30)

        async def __aexit__(self, *_: object) -> None: ...

    monkeypatch.setattr(health, "READINESS_TIMEOUT_SECONDS", 0.05)
    app = create_app()
    app.dependency_overrides[get_engine] = HangingEngine

    with TestClient(app) as client:
        response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["checks"]["database"] == "unreachable"


def test_invalid_environment_stops_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RXASSIST_ENVIRONMENT", "staging-typo")
    get_settings.cache_clear()

    with pytest.raises(ValidationError):
        create_app()


def test_database_password_is_hidden_when_settings_are_printed() -> None:
    assert "not-a-real-password" not in repr(Settings())
