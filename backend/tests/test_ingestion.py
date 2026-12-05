import uuid
from pathlib import Path

import pymupdf
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import hash_password
from app.db.models import Document, DocumentChunk, User
from app.db.session import Base
from app.services import ingestion, storage
from app.services.embeddings import EmbeddingServiceError


@pytest.fixture()
def db_session_factory(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(settings, "storage_backend", "local")
    monkeypatch.setattr(settings, "local_storage_dir", str(tmp_path))

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    yield TestingSessionLocal
    Base.metadata.drop_all(bind=engine)


def _make_pdf_bytes(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def _seed_user_and_doc(
    session_factory,
    filename: str,
    file_type: str,
    content: bytes,
) -> tuple[uuid.UUID, uuid.UUID]:
    db = session_factory()
    user = User(
        email=f"user_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("StrongPassword123!"),
    )
    db.add(user)
    db.flush()

    doc_id = uuid.uuid4()
    key = storage.build_object_key(user.id, doc_id)
    storage.upload_private_object(key, content, "application/octet-stream")

    doc = Document(
        id=doc_id,
        user_id=user.id,
        filename=filename,
        file_type=file_type,
        file_size=len(content),
        storage_key=key,
        status="pending",
    )
    db.add(doc)
    db.commit()
    user_id = user.id
    db.close()
    return user_id, doc_id


def test_ingestion_success_and_idempotent_reprocessing(
    db_session_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        ingestion,
        "embed_document_chunks",
        lambda texts: [[0.25] * 768 for _ in texts],
    )

    pdf_bytes = _make_pdf_bytes(["Page one content.", "Page two content."])
    user_id, doc_id = _seed_user_and_doc(db_session_factory, "guide.pdf", "pdf", pdf_bytes)

    ingestion.process_document_ingestion(doc_id, user_id, session_factory=db_session_factory)

    db = db_session_factory()
    doc = db.scalar(select(Document).where(Document.id == doc_id))
    assert doc is not None
    assert doc.status == "completed"
    assert doc.page_count == 2
    assert doc.error_message is None

    chunks = list(db.scalars(select(DocumentChunk).where(DocumentChunk.document_id == doc_id)).all())
    assert len(chunks) == 2
    assert chunks[0].user_id == user_id
    assert chunks[0].page_number == 1
    assert chunks[0].location_label == "Page 1"
    assert len(chunks[0].embedding) == 768
    assert chunks[1].page_number == 2
    db.close()

    # Reprocess the same document: should not create duplicate chunks
    ingestion.process_document_ingestion(doc_id, user_id, session_factory=db_session_factory)

    db = db_session_factory()
    chunks_after = list(
        db.scalars(select(DocumentChunk).where(DocumentChunk.document_id == doc_id)).all()
    )
    assert len(chunks_after) == 2
    db.close()


def test_ingestion_failure_marks_failed_with_safe_message(
    db_session_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. Scanned/blank PDF failure
    blank_pdf = _make_pdf_bytes(["", ""])
    user_id, doc_id = _seed_user_and_doc(db_session_factory, "scan.pdf", "pdf", blank_pdf)

    ingestion.process_document_ingestion(doc_id, user_id, session_factory=db_session_factory)

    db = db_session_factory()
    doc = db.scalar(select(Document).where(Document.id == doc_id))
    assert doc is not None
    assert doc.status == "failed"
    assert doc.error_message is not None
    assert "scanned" in doc.error_message.lower()
    db.close()

    # 2. Embedding service failure
    def _fail_embed(_texts):
        raise EmbeddingServiceError("raw internal details should not leak")

    monkeypatch.setattr(ingestion, "embed_document_chunks", _fail_embed)
    user_id2, doc_id2 = _seed_user_and_doc(db_session_factory, "notes.txt", "txt", b"Hello world")

    ingestion.process_document_ingestion(doc_id2, user_id2, session_factory=db_session_factory)

    db = db_session_factory()
    doc2 = db.scalar(select(Document).where(Document.id == doc_id2))
    assert doc2 is not None
    assert doc2.status == "failed"
    assert doc2.error_message == "Failed to generate embeddings for this document."
    db.close()
