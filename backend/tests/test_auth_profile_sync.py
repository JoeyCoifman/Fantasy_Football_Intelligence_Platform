"""Tests for Fantasy IQ auth profile synchronization."""

import os
import base64
import json
from types import SimpleNamespace
from uuid import UUID

os.environ["DATABASE_URL"] = "postgresql://user:password@localhost:5432/test_database"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models  # noqa: F401
from app.auth import get_authenticated_claims, get_current_user
from app.database import Base, get_db
from app.main import app
from api.routes import auth as auth_routes
from models.user import User


USER_ID = UUID("aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa")

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def override_get_db():
    database = TestingSessionLocal()

    try:
        yield database
    finally:
        database.close()


def override_claims():
    return {
        "sub": str(USER_ID),
        "email": "newuser@example.com",
        "user_metadata": {
            "display_name": "New User",
        },
    }


def override_current_user():
    database = TestingSessionLocal()
    try:
        return database.get(User, USER_ID)
    finally:
        database.close()


class AuthProfileSyncTests:
    pass


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    app.dependency_overrides[get_db] = override_get_db


def teardown_function():
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def test_sync_profile_creates_user_row():
    app.dependency_overrides[get_authenticated_claims] = override_claims
    client = TestClient(app)

    response = client.post(
        "/api/v1/auth/sync-profile",
        json={"display_name": "Created User"},
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(USER_ID)
    assert response.json()["email"] == "newuser@example.com"
    assert response.json()["display_name"] == "Created User"

    database = TestingSessionLocal()
    try:
        user = database.get(User, USER_ID)
        assert user is not None
        assert user.email == "newuser@example.com"
    finally:
        database.close()


def test_auth_me_returns_synced_profile():
    database = TestingSessionLocal()
    try:
        database.add(
            User(
                id=USER_ID,
                email="newuser@example.com",
                display_name="New User",
            )
        )
        database.commit()
    finally:
        database.close()

    app.dependency_overrides[get_current_user] = override_current_user
    client = TestClient(app)

    response = client.get("/api/v1/auth/me")

    assert response.status_code == 200
    assert response.json()["display_name"] == "New User"


def encoded_supabase_key(role: str) -> str:
    def segment(payload: dict) -> str:
        raw = json.dumps(payload).encode("utf-8")
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    return f"{segment({'alg': 'HS256'})}.{segment({'role': role})}.signature"


def test_public_auth_config_rejects_service_role_key(monkeypatch):
    monkeypatch.setattr(auth_routes.settings, "SUPABASE_BROWSER_KEY", None)
    monkeypatch.setattr(
        auth_routes.settings,
        "SUPABASE_ANON_KEY",
        encoded_supabase_key("service_role"),
    )

    response = TestClient(app).get("/api/v1/auth/config")

    assert response.status_code == 503
    assert "safely" in response.json()["detail"]


def test_public_auth_config_accepts_anon_key(monkeypatch):
    public_key = encoded_supabase_key("anon")
    monkeypatch.setattr(auth_routes.settings, "SUPABASE_BROWSER_KEY", public_key)

    response = TestClient(app).get("/api/v1/auth/config")

    assert response.status_code == 200
    assert response.json()["supabase_anon_key"] == public_key


def test_register_creates_confirmed_auth_user_and_profile(monkeypatch):
    created_payloads = []

    class DummyAdmin:
        def create_user(self, payload):
            created_payloads.append(payload)
            return SimpleNamespace(
                user=SimpleNamespace(
                    id=str(USER_ID),
                )
            )

    class DummyAuth:
        admin = DummyAdmin()

    class DummyClient:
        auth = DummyAuth()

    monkeypatch.setattr(
        auth_routes.settings,
        "SUPABASE_SERVICE_ROLE_KEY",
        "server-secret",
    )
    monkeypatch.setattr(
        auth_routes,
        "create_client",
        lambda _url, _key: DummyClient(),
    )

    client = TestClient(app)

    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "NewUser@Example.com",
            "password": "password123",
            "display_name": "Created User",
        },
    )

    assert response.status_code == 201
    assert response.json()["id"] == str(USER_ID)
    assert response.json()["email"] == "newuser@example.com"
    assert response.json()["display_name"] == "Created User"
    assert created_payloads[0]["email_confirm"] is True

    database = TestingSessionLocal()
    try:
        user = database.get(User, USER_ID)
        assert user is not None
        assert user.email == "newuser@example.com"
    finally:
        database.close()
