import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.core.database import get_db
from app.db.models import Document, User
from app.schemas.documents import DocumentResponse
from app.services.ingestion import process_document_ingestion
from app.services.storage import (
    StorageError,
    StorageNotConfiguredError,
    build_object_key,
    delete_private_object,
    upload_private_object,
)

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])

MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_EXTENSIONS = {
    ".pdf": ("pdf", "application/pdf"),
    ".docx": (
        "docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ),
    ".txt": ("txt", "text/plain"),
}


def _validate_file_signature(ext: str, content: bytes) -> None:
    """Verify basic magic bytes / text encoding so spoofed extensions are rejected."""
    if ext == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match a valid PDF signature.",
            )
    elif ext == ".docx":
        if not content.startswith(b"PK\x03\x04"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match a valid DOCX archive.",
            )
    elif ext == ".txt":
        if b"\x00" in content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="TXT file contains binary null bytes.",
            )
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="TXT file must be valid UTF-8 text.",
            )


def _get_owned_document(
    document_id: uuid.UUID,
    current_user: User,
    db: Session,
) -> Document:
    doc = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id,
        )
    )
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    return doc


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Document:
    """Validate and store a private document, creating a pending metadata record."""
    safe_filename = Path(file.filename or "").name.strip()
    if not safe_filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required.",
        )

    ext = Path(safe_filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Allowed types: .pdf, .docx, .txt.",
        )

    content = await file.read(MAX_FILE_SIZE_BYTES + 1)
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="File exceeds the 10 MB size limit.",
        )

    _validate_file_signature(ext, content)
    file_type, canonical_mime = ALLOWED_EXTENSIONS[ext]

    doc_id = uuid.uuid4()
    storage_key = build_object_key(current_user.id, doc_id)

    try:
        upload_private_object(storage_key, content, canonical_mime)
    except (StorageNotConfiguredError, StorageError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    doc = Document(
        id=doc_id,
        user_id=current_user.id,
        filename=safe_filename[:512],
        file_type=file_type,
        file_size=len(content),
        storage_key=storage_key,
        status="pending",
    )
    try:
        db.add(doc)
        db.commit()
        db.refresh(doc)
    except Exception as exc:
        db.rollback()
        try:
            delete_private_object(storage_key)
        except Exception:
            pass
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save document metadata.",
        ) from exc

    background_tasks.add_task(process_document_ingestion, doc.id, current_user.id)
    return doc


@router.get("", response_model=list[DocumentResponse])
def list_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Document]:
    """List all documents owned by the authenticated user."""
    return list(
        db.scalars(
            select(Document)
            .where(Document.user_id == current_user.id)
            .order_by(Document.created_at.desc())
        ).all()
    )


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Document:
    """Get metadata for one owned document."""
    return _get_owned_document(document_id, current_user, db)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete an owned document from private storage and the database."""
    doc = _get_owned_document(document_id, current_user, db)

    try:
        delete_private_object(doc.storage_key)
    except (StorageNotConfiguredError, StorageError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to delete file from private storage; metadata preserved.",
        ) from exc

    db.delete(doc)
    db.commit()
