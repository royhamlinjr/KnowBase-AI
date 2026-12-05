import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import get_db
from app.db.models import Message
from app.db.session import Base
from app.main import app


@pytest.fixture()
def db_and_client(monkeypatch: pytest.MonkeyPatch):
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
        yield TestingSessionLocal, test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def _register_and_login(client: TestClient, email: str) -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!"},
    )
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword123!"},
    )
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_conversation_crud_and_ordering(db_and_client) -> None:
    SessionLocal, client = db_and_client
    headers = _register_and_login(client, "chat@example.com")

    c1 = client.post("/api/v1/conversations", headers=headers, json={"title": "First"})
    assert c1.status_code == 201
    c1_id = c1.json()["id"]

    c2 = client.post("/api/v1/conversations", headers=headers, json={})
    assert c2.status_code == 201
    assert c2.json()["title"] == "New Conversation"
    c2_id = c2.json()["id"]

    # Seed messages in c1 with explicit timestamps to verify chronological ordering
    db = SessionLocal()
    t0 = datetime.now(timezone.utc)
    db.add_all(
        [
            Message(
                conversation_id=uuid.UUID(c1_id),
                role="assistant",
                content="Second message",
                sources=[{"filename": "doc.pdf", "page_number": 2}],
                created_at=t0 + timedelta(seconds=10),
            ),
            Message(
                conversation_id=uuid.UUID(c1_id),
                role="user",
                content="First message",
                sources=None,
                created_at=t0,
            ),
        ]
    )
    db.commit()
    db.close()

    list_res = client.get("/api/v1/conversations", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 2
    assert list_res.json()[0]["id"] == c2_id

    get_res = client.get(f"/api/v1/conversations/{c1_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["title"] == "First"

    msgs_res = client.get(f"/api/v1/conversations/{c1_id}/messages", headers=headers)
    assert msgs_res.status_code == 200
    msgs = msgs_res.json()
    assert [m["content"] for m in msgs] == ["First message", "Second message"]
    assert msgs[1]["sources"] == [{"filename": "doc.pdf", "page_number": 2}]

    del_res = client.delete(f"/api/v1/conversations/{c1_id}", headers=headers)
    assert del_res.status_code == 204
    assert client.get(f"/api/v1/conversations/{c1_id}", headers=headers).status_code == 404


def test_conversation_cross_user_access_denied(db_and_client) -> None:
    _, client = db_and_client
    headers_a = _register_and_login(client, "usera_chat@example.com")
    headers_b = _register_and_login(client, "userb_chat@example.com")

    conv = client.post("/api/v1/conversations", headers=headers_a, json={"title": "Private"})
    assert conv.status_code == 201
    conv_id = conv.json()["id"]

    assert client.get("/api/v1/conversations", headers=headers_b).json() == []
    assert client.get(f"/api/v1/conversations/{conv_id}", headers=headers_b).status_code == 404
    assert (
        client.get(f"/api/v1/conversations/{conv_id}/messages", headers=headers_b).status_code
        == 404
    )
    assert client.delete(f"/api/v1/conversations/{conv_id}", headers=headers_b).status_code == 404
