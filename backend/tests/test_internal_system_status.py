"""Operational endpoints must not expose job details to ordinary users."""

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from api.routes import system


@pytest.mark.parametrize("path", ["/status", "/history", "/runs/1"])
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer ordinary-user"}, {"X-Operations-Token": "incorrect"}])
def test_operations_require_separate_secret(monkeypatch, path, headers):
    monkeypatch.setattr(system.settings, "SYSTEM_STATUS_TOKEN", "test-operations-secret")
    database = MagicMock()
    monkeypatch.setattr(system, "SessionLocal", database)
    response = TestClient(app).get(f"/api/v1/system{path}", headers=headers)
    assert response.status_code == 403
    database.assert_not_called()


def test_operations_disabled_without_configuration(monkeypatch):
    monkeypatch.setattr(system.settings, "SYSTEM_STATUS_TOKEN", None)
    assert TestClient(app).get("/api/v1/system/status").status_code == 404


def test_operator_can_read_status(monkeypatch):
    monkeypatch.setattr(system.settings, "SYSTEM_STATUS_TOKEN", "test-operations-secret")
    database = MagicMock()
    database.scalar.return_value = None
    database.scalars.return_value.all.return_value = []
    monkeypatch.setattr(system, "SessionLocal", lambda: database)
    response = TestClient(app).get("/api/v1/system/status", headers={"X-Operations-Token": "test-operations-secret"})
    assert response.status_code == 200
    assert response.json()["status"] == "NEVER_UPDATED"
    database.close.assert_called_once()


def test_health_is_public_and_diagnostics_not_in_openapi():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "healthy"}
    assert not any("/system/" in path for path in client.get("/openapi.json").json()["paths"])
