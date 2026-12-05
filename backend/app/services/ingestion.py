import logging
import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import SessionLocal
from app.db.models import Document, DocumentChunk
from app.services.chunker import chunk_extraction_result
from app.services.embeddings import (
    EmbeddingNotConfiguredError,
    EmbeddingRateLimitError,
    EmbeddingServiceError,
    embed_document_chunks,
)
from app.services.extractor import DocumentExtractionError, extract_document_text
from app.services.storage import StorageError, StorageNotConfiguredError, download_private_object

logger = logging.getLogger(__name__)


def _safe_error_message(exc: Exception) -> str:
    """Return a user-safe error message without exposing internal details or secrets."""
    if isinstance(exc, DocumentExtractionError):
        return str(exc)
    if isinstance(exc, (StorageNotConfiguredError, StorageError)):
        return "Failed to retrieve document from private storage."
    if isinstance(exc, EmbeddingNotConfiguredError):
        return "Embedding service is not configured."
    if isinstance(exc, EmbeddingRateLimitError):
        return "Embedding service is temporarily rate-limited. Please try again shortly."
    if isinstance(exc, EmbeddingServiceError):
        return "Failed to generate embeddings for this document."
    return "An unexpected error occurred while processing the document."


def process_document_ingestion(
    document_id: uuid.UUID,
    user_id: uuid.UUID,
    session_factory: sessionmaker[Session] | None = None,
) -> None:
    """
    Orchestrate document ingestion:
    processing -> download -> extract -> chunk -> embed -> bulk-save -> completed.

    NOTE: Scheduled via FastAPI BackgroundTasks for the MVP prototype.
    BackgroundTasks runs in-process and is NOT a durable production job queue;
    if the server restarts mid-task, pending/processing jobs will not resume automatically.
    """
    factory = session_factory or SessionLocal
    if factory is None:
        logger.error("Database session factory is not configured.")
        return

    db = factory()
    try:
        doc = db.scalar(
            select(Document).where(
                Document.id == document_id,
                Document.user_id == user_id,
            )
        )
        if doc is None:
            return

        doc.status = "processing"
        doc.error_message = None
        db.commit()

        raw_bytes = download_private_object(doc.storage_key)
        extraction = extract_document_text(raw_bytes, doc.file_type)
        chunks = chunk_extraction_result(doc.id, extraction)
        if not chunks:
            raise DocumentExtractionError("No text chunks could be created from this document.")

        vectors = embed_document_chunks([c.content for c in chunks])

        # Idempotent reprocessing: remove any prior chunks for this owned document
        db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.document_id == doc.id,
                DocumentChunk.user_id == user_id,
            )
        )

        chunk_rows = [
            DocumentChunk(
                document_id=doc.id,
                user_id=user_id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                page_number=chunk.page_number,
                section_title=chunk.section_title,
                location_label=chunk.location_label,
                embedding=vector,
            )
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]
        db.add_all(chunk_rows)

        doc.page_count = extraction.page_count
        doc.status = "completed"
        doc.error_message = None
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.exception("Document ingestion failed for document_id=%s", document_id)
        doc = db.scalar(
            select(Document).where(
                Document.id == document_id,
                Document.user_id == user_id,
            )
        )
        if doc is not None:
            doc.status = "failed"
            doc.error_message = _safe_error_message(exc)
            db.commit()
    finally:
        db.close()
