import uuid

from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.db.models import Conversation, Message, User, utc_now
from app.schemas.conversations import (
    AskRequest,
    AskResponse,
    ConversationCreateRequest,
    ConversationResponse,
    MessageResponse,
)
from app.services.embeddings import (
    EmbeddingNotConfiguredError,
    EmbeddingRateLimitError,
    EmbeddingServiceError,
)
from app.services.rag import (
    GenerationNotConfiguredError,
    GenerationRateLimitError,
    GenerationServiceError,
    generate_grounded_answer,
    retrieve_relevant_chunks,
)

router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])


def _get_owned_conversation(
    conversation_id: uuid.UUID,
    current_user: User,
    db: Session,
) -> Conversation:
    conv = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    )
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    return conv


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreateRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Conversation:
    """Create a new conversation owned by the authenticated user."""
    title = (
        payload.title.strip()
        if payload and payload.title and payload.title.strip()
        else "New Conversation"
    )
    conv = Conversation(user_id=current_user.id, title=title)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


@router.get("", response_model=list[ConversationResponse])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Conversation]:
    """List conversations owned by the authenticated user, newest updated first."""
    return list(
        db.scalars(
            select(Conversation)
            .where(Conversation.user_id == current_user.id)
            .order_by(Conversation.updated_at.desc(), Conversation.created_at.desc())
        ).all()
    )


@router.get("/{conversation_id}", response_model=ConversationResponse)
def get_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Conversation:
    """Get one owned conversation."""
    return _get_owned_conversation(conversation_id, current_user, db)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete an owned conversation and its messages."""
    conv = _get_owned_conversation(conversation_id, current_user, db)
    db.delete(conv)
    db.commit()


@router.get("/{conversation_id}/messages", response_model=list[MessageResponse])
def list_conversation_messages(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Message]:
    """List messages for an owned conversation in chronological order."""
    conv = _get_owned_conversation(conversation_id, current_user, db)
    return list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conv.id)
            .order_by(Message.created_at.asc())
        ).all()
    )


@router.post("/{conversation_id}/ask", response_model=AskResponse)
def ask_in_conversation(
    conversation_id: uuid.UUID,
    payload: AskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AskResponse:
    """Retrieve user-scoped chunks, generate a grounded answer, and persist both messages."""
    conv = _get_owned_conversation(conversation_id, current_user, db)
    question = payload.question.strip()
    if not question:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Question cannot be empty.",
        )

    try:
        chunks = retrieve_relevant_chunks(
            db=db,
            user_id=current_user.id,
            question=question,
            top_k=settings.rag_top_k,
            document_ids=payload.document_ids,
            max_cosine_distance=settings.rag_max_cosine_distance,
        )
        answer_text, citations = generate_grounded_answer(question, chunks)
    except (EmbeddingNotConfiguredError, GenerationNotConfiguredError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except (EmbeddingRateLimitError, GenerationRateLimitError) as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from exc
    except (EmbeddingServiceError, GenerationServiceError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content=question,
        sources=None,
    )
    assistant_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=answer_text,
        sources=[asdict(c) for c in citations],
    )
    if conv.title == "New Conversation":
        compact = " ".join(question.split())
        if len(compact) <= 50:
            conv.title = compact
        else:
            trimmed = compact[:50].rsplit(" ", 1)[0].strip()
            conv.title = f"{trimmed or compact[:50]}..."
    conv.updated_at = utc_now()

    db.add_all([user_msg, assistant_msg])
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return AskResponse(
        user_message=MessageResponse.model_validate(user_msg),
        assistant_message=MessageResponse.model_validate(assistant_msg),
    )
