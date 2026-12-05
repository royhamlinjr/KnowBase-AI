import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import get_db
from app.db.models import Conversation, Document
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


def _register_and_login(client: TestClient, email: str) -> tuple[str, dict[str, str]]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!"},
    )
    user_id = reg.json()["id"]
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword123!"},
    )
    return user_id, {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_dashboard_stats_user_scoped(db_and_client) -> None:
    SessionLocal, client = db_and_client
    user_a_id, headers_a = _register_and_login(client, "dash_a@example.com")
    user_b_id, headers_b = _register_and_login(client, "dash_b@example.com")

    db = SessionLocal()
    db.add_all(
        [
            Document(
                user_id=uuid.UUID(user_a_id),
                filename="a1.pdf",
                file_type="pdf",
                file_size=100,
                storage_key="k1",
                status="completed",
            ),
            Document(
                user_id=uuid.UUID(user_a_id),
                filename="a2.txt",
                file_type="txt",
                file_size=50,
                storage_key="k2",
                status="pending",
            ),
            Document(
                user_id=uuid.UUID(user_b_id),
                filename="b1.pdf",
                file_type="pdf",
                file_size=200,
                storage_key="k3",
                status="completed",
            ),
            Conversation(user_id=uuid.UUID(user_a_id), title="Conv A1"),
        ]
    )
    db.commit()
    db.close()

    res_a = client.get("/api/v1/dashboard/stats", headers=headers_a)
    assert res_a.status_code == 200
    data_a = res_a.json()
    assert data_a["total_documents"] == 2
    assert data_a["processed_documents"] == 1
    assert data_a["total_conversations"] == 1
    assert len(data_a["recent_documents"]) == 2
    assert len(data_a["recent_conversations"]) == 1

    res_b = client.get("/api/v1/dashboard/stats", headers=headers_b)
    assert res_b.status_code == 200
    data_b = res_b.json()
    assert data_b["total_documents"] == 1
    assert data_b["processed_documents"] == 1
    assert data_b["total_conversations"] == 0
