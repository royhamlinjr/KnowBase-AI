import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.models import Document, DocumentChunk, User
from app.db.session import Base
from app.services import rag


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    yield db
    db.close()
    Base.metadata.drop_all(bind=engine)


def _seed_user_doc_chunk(
    db,
    email: str,
    filename: str,
    content: str,
    embedding: list[float],
    page_number: int | None = 1,
    status: str = "completed",
) -> tuple[User, Document]:
    user = User(email=email, password_hash=hash_password("StrongPassword123!"))
    db.add(user)
    db.flush()

    doc = Document(
        user_id=user.id,
        filename=filename,
        file_type="pdf",
        file_size=100,
        storage_key=f"users/{user.id}/doc/original",
        status=status,
        page_count=1,
    )
    db.add(doc)
    db.flush()

    chunk = DocumentChunk(
        document_id=doc.id,
        user_id=user.id,
        chunk_index=0,
        content=content,
        page_number=page_number,
        section_title=None,
        location_label=f"Page {page_number}" if page_number else "Text Document",
        embedding=embedding,
    )
    db.add(chunk)
    db.commit()
    return user, doc


def test_retrieve_relevant_chunks_and_cross_user_isolation(
    db_session, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Query vector points along dimension 0
    query_vec = [1.0] + [0.0] * 767
    monkeypatch.setattr(rag, "embed_query", lambda _q: query_vec)

    user_a, doc_a = _seed_user_doc_chunk(
        db_session,
        email="a@example.com",
        filename="a_guide.pdf",
        content="User A relevant answer",
        embedding=[0.95] + [0.05] * 767,
        page_number=3,
    )
    # User B has an even closer vector, but MUST NEVER be returned to User A
    _seed_user_doc_chunk(
        db_session,
        email="b@example.com",
        filename="b_secret.pdf",
        content="User B secret",
        embedding=[1.0] + [0.0] * 767,
        page_number=1,
    )

    results = rag.retrieve_relevant_chunks(db_session, user_id=user_a.id, question="test?", top_k=5)
    assert len(results) == 1
    assert results[0].document_id == doc_a.id
    assert results[0].filename == "a_guide.pdf"
    assert results[0].content == "User A relevant answer"
    assert results[0].page_number == 3
    assert results[0].location_label == "Page 3"
    assert results[0].score > 0.5


def test_retrieve_filters_by_document_ids(
    db_session, monkeypatch: pytest.MonkeyPatch
) -> None:
    query_vec = [1.0] + [0.0] * 767
    monkeypatch.setattr(rag, "embed_query", lambda _q: query_vec)

    user, doc1 = _seed_user_doc_chunk(
        db_session,
        email="multi@example.com",
        filename="doc1.pdf",
        content="Doc 1 content",
        embedding=[1.0] + [0.0] * 767,
    )
    doc2 = Document(
        user_id=user.id,
        filename="doc2.pdf",
        file_type="pdf",
        file_size=100,
        storage_key=f"users/{user.id}/doc2/original",
        status="completed",
        page_count=1,
    )
    db_session.add(doc2)
    db_session.flush()
    db_session.add(
        DocumentChunk(
            document_id=doc2.id,
            user_id=user.id,
            chunk_index=0,
            content="Doc 2 content",
            page_number=1,
            section_title=None,
            location_label="Page 1",
            embedding=[0.9] + [0.1] * 767,
        )
    )
    db_session.commit()

    filtered = rag.retrieve_relevant_chunks(
        db_session,
        user_id=user.id,
        question="test?",
        document_ids=[doc2.id],
    )
    assert len(filtered) == 1
    assert filtered[0].document_id == doc2.id
    assert filtered[0].filename == "doc2.pdf"
