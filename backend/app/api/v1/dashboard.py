from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.core.database import get_db
from app.db.models import Conversation, Document, User
from app.schemas.dashboard import DashboardStatsResponse

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardStatsResponse:
    """Return real document and conversation summary stats for the current user."""
    total_documents = db.scalar(
        select(func.count(Document.id)).where(Document.user_id == current_user.id)
    ) or 0

    processed_documents = db.scalar(
        select(func.count(Document.id)).where(
            Document.user_id == current_user.id,
            Document.status == "completed",
        )
    ) or 0

    total_conversations = db.scalar(
        select(func.count(Conversation.id)).where(Conversation.user_id == current_user.id)
    ) or 0

    recent_documents = list(
        db.scalars(
            select(Document)
            .where(Document.user_id == current_user.id)
            .order_by(Document.created_at.desc())
            .limit(5)
        ).all()
    )

    recent_conversations = list(
        db.scalars(
            select(Conversation)
            .where(Conversation.user_id == current_user.id)
            .order_by(Conversation.updated_at.desc(), Conversation.created_at.desc())
            .limit(5)
        ).all()
    )

    return DashboardStatsResponse(
        total_documents=total_documents,
        processed_documents=processed_documents,
        total_conversations=total_conversations,
        recent_documents=recent_documents,
        recent_conversations=recent_conversations,
    )
