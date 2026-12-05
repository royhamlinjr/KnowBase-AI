from pydantic import BaseModel

from app.schemas.conversations import ConversationResponse
from app.schemas.documents import DocumentResponse


class DashboardStatsResponse(BaseModel):
    total_documents: int
    processed_documents: int
    total_conversations: int
    recent_documents: list[DocumentResponse]
    recent_conversations: list[ConversationResponse]
