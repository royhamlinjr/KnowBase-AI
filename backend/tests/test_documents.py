from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import get_db
from app.db.session import Base
from app.main import app


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(settings, "jwt_secret_key", "test-only-secret-key-at-least-32-bytes")
    monkeypatch.setattr(settings, "storage_backend", "local")
    monkeypatch.setattr(settings, "local_storage_dir", str(tmp_path))
    monkeypatch.setattr(
        "app.api.v1.documents.process_document_ingestion",
        lambda *args, **kwargs: None,
    )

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


def _register_and_login(client: TestClient, email: str) -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!"},
    )
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword123!"},
    )
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_upload_list_get_delete_document(client: TestClient) -> None:
    headers = _register_and_login(client, "owner@example.com")

    upload_res = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("notes.txt", b"Hello KnowBase AI", "text/plain")},
    )
    assert upload_res.status_code == 202
    doc = upload_res.json()
    assert doc["filename"] == "notes.txt"
    assert doc["file_type"] == "txt"
    assert doc["file_size"] == len(b"Hello KnowBase AI")
    assert doc["status"] == "pending"
    assert doc["storage_key"].startswith("users/")

    list_res = client.get("/api/v1/documents", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    get_res = client.get(f"/api/v1/documents/{doc['id']}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == doc["id"]

    del_res = client.delete(f"/api/v1/documents/{doc['id']}", headers=headers)
    assert del_res.status_code == 204

    after_del = client.get(f"/api/v1/documents/{doc['id']}", headers=headers)
    assert after_del.status_code == 404


def test_reject_invalid_file_type_and_signature(client: TestClient) -> None:
    headers = _register_and_login(client, "val@example.com")

    bad_ext = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    spoofed_pdf = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("fake.pdf", b"not-a-pdf", "application/pdf")},
    )
    assert spoofed_pdf.status_code == 400


def test_reject_empty_and_oversized_file(client: TestClient) -> None:
    headers = _register_and_login(client, "size@example.com")

    empty = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert empty.status_code == 400

    oversized_bytes = b"a" * (10 * 1024 * 1024 + 1)
    too_big = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("big.txt", oversized_bytes, "text/plain")},
    )
    assert too_big.status_code == 413


def test_cross_user_access_denied(client: TestClient) -> None:
    user_a_headers = _register_and_login(client, "usera@example.com")
    user_b_headers = _register_and_login(client, "userb@example.com")

    upload_res = client.post(
        "/api/v1/documents/upload",
        headers=user_a_headers,
        files={"file": ("secret.pdf", b"%PDF-1.4\n...", "application/pdf")},
    )
    assert upload_res.status_code == 202
    doc_id = upload_res.json()["id"]

    # User B cannot see User A's document in list, get, or delete
    b_list = client.get("/api/v1/documents", headers=user_b_headers)
    assert b_list.status_code == 200
    assert b_list.json() == []

    b_get = client.get(f"/api/v1/documents/{doc_id}", headers=user_b_headers)
    assert b_get.status_code == 404

    b_del = client.delete(f"/api/v1/documents/{doc_id}", headers=user_b_headers)
    assert b_del.status_code == 404
