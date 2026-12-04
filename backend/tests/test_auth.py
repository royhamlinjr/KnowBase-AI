from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_access_token
from app.db.session import Base
from app.main import app


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "jwt_secret_key", "test-only-secret-key-at-least-32-bytes")

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def test_register_and_login_success(client: TestClient) -> None:
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "Alice@Example.com",
            "password": "StrongPassword123!",
            "full_name": "Alice Doe",
        },
    )
    assert reg_res.status_code == 201
    reg_data = reg_res.json()
    assert reg_data["email"] == "alice@example.com"
    assert reg_data["full_name"] == "Alice Doe"
    assert "id" in reg_data
    assert "password_hash" not in reg_data
    assert "password" not in reg_data

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert login_res.status_code == 200
    login_data = login_res.json()
    assert login_data["token_type"] == "bearer"
    assert login_data["access_token"]
    assert login_data["user"]["email"] == "alice@example.com"
    assert "password_hash" not in login_data["user"]


def test_register_duplicate_email(client: TestClient) -> None:
    payload = {"email": "dup@example.com", "password": "StrongPassword123!"}
    first = client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post("/api/v1/auth/register", json=payload)
    assert second.status_code == 409


def test_login_invalid_password(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/register",
        json={"email": "bob@example.com", "password": "CorrectPassword123!"},
    )
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "WrongPassword!"},
    )
    assert res.status_code == 401


def test_me_endpoint_valid_token(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/register",
        json={"email": "me@example.com", "password": "StrongPassword123!", "full_name": "Me"},
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "me@example.com", "password": "StrongPassword123!"},
    )
    token = login_res.json()["access_token"]

    me_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data["email"] == "me@example.com"
    assert me_data["full_name"] == "Me"
    assert "password_hash" not in me_data


def test_me_endpoint_missing_invalid_expired_tokens(client: TestClient) -> None:
    # Missing token
    missing = client.get("/api/v1/auth/me")
    assert missing.status_code == 401

    # Invalid token
    invalid = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-real-jwt"},
    )
    assert invalid.status_code == 401

    # Expired token
    reg_res = client.post(
        "/api/v1/auth/register",
        json={"email": "exp@example.com", "password": "StrongPassword123!"},
    )
    user_id = reg_res.json()["id"]
    expired_token = create_access_token(
        subject=user_id,
        expires_delta=timedelta(minutes=-5),
    )
    expired = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired.status_code == 401
