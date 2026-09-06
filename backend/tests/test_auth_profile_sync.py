"""Tests for Fantasy IQ auth profile synchronization."""

import os
import base64
import json
import pytest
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
from supabase_auth.errors import AuthApiError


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


OLD_USER_ID = UUID("bbbbbbbb-bbbb-4bbb-bbbb-bbbbbbbbbbbb")


def install_stale_profile(monkeypatch, lookup_error=None, create_error=None):
    with TestingSessionLocal.begin() as database:
        database.add(User(id=OLD_USER_ID, email="newuser@example.com", display_name="Old identity"))
    calls = []

    class Admin:
        def get_user_by_id(self, user_id):
            assert user_id == str(OLD_USER_ID)
            if lookup_error:
                raise lookup_error
            return SimpleNamespace(user=SimpleNamespace(id=user_id))

        def create_user(self, payload):
            calls.append("create")
            if create_error:
                raise create_error
            return SimpleNamespace(user=SimpleNamespace(id=str(USER_ID)))

        def delete_user(self, user_id):
            calls.append(("delete", user_id))

    client = SimpleNamespace(auth=SimpleNamespace(admin=Admin()))
    monkeypatch.setattr(auth_routes.settings, "SUPABASE_SERVICE_ROLE_KEY", "server-secret")
    monkeypatch.setattr(auth_routes, "create_client", lambda *_: client)
    return calls


def register_test_account():
    return TestClient(app).post("/api/v1/auth/register", json={
        "email": "NewUser@example.com", "password": "password123", "display_name": "New identity",
    })


def test_deleted_auth_user_does_not_block_registration(monkeypatch):
    install_stale_profile(monkeypatch, AuthApiError("Deleted", 404, "user_not_found"))
    assert register_test_account().status_code == 201
    with TestingSessionLocal() as database:
        assert database.get(User, USER_ID).email == "newuser@example.com"
        old = database.get(User, OLD_USER_ID)
        assert old.email == f"deleted-{OLD_USER_ID}@accounts.example.com"
        assert old.display_name == "Old identity"


def test_existing_auth_account_still_blocks_duplicate_registration(monkeypatch):
    calls = install_stale_profile(monkeypatch)
    assert register_test_account().status_code == 409
    assert calls == []
    with TestingSessionLocal() as database:
        assert database.get(User, OLD_USER_ID).email == "newuser@example.com"


@pytest.mark.parametrize("error", [
    AuthApiError("Unavailable", 503, "unexpected_failure"),
    AuthApiError("Not authorized", 401, "not_admin"),
    AuthApiError("Wrong endpoint", 404, None),
    ConnectionError("Connection failed"),
])
def test_lookup_failures_never_retire_profiles(monkeypatch, error):
    calls = install_stale_profile(monkeypatch, error)
    assert register_test_account().status_code == 503
    assert calls == []
    with TestingSessionLocal() as database:
        assert database.get(User, OLD_USER_ID).email == "newuser@example.com"


def test_signup_failure_rolls_back_stale_profile_change(monkeypatch):
    install_stale_profile(monkeypatch, AuthApiError("Deleted", 404, "user_not_found"),
                          AuthApiError("Email already registered", 422, "email_exists"))
    assert register_test_account().status_code == 409
    with TestingSessionLocal() as database:
        assert database.get(User, OLD_USER_ID).email == "newuser@example.com"
        assert database.get(User, USER_ID) is None


def test_sync_recovers_recreated_auth_identity(monkeypatch):
    install_stale_profile(monkeypatch, AuthApiError("Deleted", 404, "user_not_found"))
    app.dependency_overrides[get_authenticated_claims] = override_claims
    response = TestClient(app).post("/api/v1/auth/sync-profile", json={"display_name": "New identity"})
    assert response.status_code == 200
    assert response.json()["id"] == str(USER_ID)


def test_profile_commit_failure_removes_new_auth_user(monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError
    calls = install_stale_profile(monkeypatch, AuthApiError("Deleted", 404, "user_not_found"))
    database = TestingSessionLocal()
    app.dependency_overrides[get_db] = lambda: database
    monkeypatch.setattr(database, "commit", lambda: (_ for _ in ()).throw(SQLAlchemyError("Write failed")))
    try:
        assert register_test_account().status_code == 503
        assert calls == ["create", ("delete", str(USER_ID))]
        assert database.get(User, OLD_USER_ID).email == "newuser@example.com"
        assert database.get(User, USER_ID) is None
    finally:
        database.close()
