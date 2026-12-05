import math
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Document, DocumentChunk
from app.services.embeddings import embed_query


@dataclass(frozen=True)
class RetrievedChunk:
    """A retrieved document chunk with source metadata and similarity score."""

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str
    content: str
    page_number: int | None
    section_title: str | None
    location_label: str
    score: float


def _cosine_distance(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 1.0
    return 1.0 - (dot / (norm_a * norm_b))


def retrieve_relevant_chunks(
    db: Session,
    user_id: uuid.UUID,
    question: str,
    top_k: int | None = None,
    document_ids: list[uuid.UUID] | None = None,
    max_cosine_distance: float | None = None,
) -> list[RetrievedChunk]:
    """
    Embed the question and retrieve the top-K most relevant chunks
    strictly scoped to `user_id` (and optionally `document_ids`).
    """
    k = top_k if top_k is not None else settings.rag_top_k
    if k <= 0:
        raise ValueError("top_k must be positive.")

    query_vector = embed_query(question)

    base_filters = [
        DocumentChunk.user_id == user_id,
        Document.user_id == user_id,
        Document.status == "completed",
    ]
    if document_ids:
        base_filters.append(Document.id.in_(document_ids))

    dialect_name = db.bind.dialect.name if db.bind is not None else "postgresql"

    if dialect_name == "postgresql":
        distance_expr = DocumentChunk.embedding.cosine_distance(query_vector)
        stmt = (
            select(DocumentChunk, Document.filename, distance_expr.label("distance"))
            .join(Document, DocumentChunk.document_id == Document.id)
            .where(*base_filters)
            .order_by(distance_expr.asc())
            .limit(k)
        )
        rows = db.execute(stmt).all()
        results: list[RetrievedChunk] = []
        for chunk, filename, distance in rows:
            dist = float(distance)
            if max_cosine_distance is not None and dist > max_cosine_distance:
                continue
            results.append(
                RetrievedChunk(
                    chunk_id=chunk.id,
                    document_id=chunk.document_id,
                    filename=filename,
                    content=chunk.content,
                    page_number=chunk.page_number,
                    section_title=chunk.section_title,
                    location_label=chunk.location_label,
                    score=max(0.0, 1.0 - dist),
                )
            )
        return results

    # Fallback for SQLite unit tests (pgvector <=> operator is PostgreSQL-only)
    stmt = (
        select(DocumentChunk, Document.filename)
        .join(Document, DocumentChunk.document_id == Document.id)
        .where(*base_filters)
    )
    rows = db.execute(stmt).all()
    scored: list[tuple[float, DocumentChunk, str]] = []
    for chunk, filename in rows:
        dist = _cosine_distance(list(chunk.embedding), query_vector)
        if max_cosine_distance is not None and dist > max_cosine_distance:
            continue
        scored.append((dist, chunk, filename))

    scored.sort(key=lambda item: item[0])
    return [
        RetrievedChunk(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            filename=filename,
            content=chunk.content,
            page_number=chunk.page_number,
            section_title=chunk.section_title,
            location_label=chunk.location_label,
            score=max(0.0, 1.0 - dist),
        )
        for dist, chunk, filename in scored[:k]
    ]
