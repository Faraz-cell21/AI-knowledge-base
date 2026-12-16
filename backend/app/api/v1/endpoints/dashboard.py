from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_active_user
from app.db.dependencies import get_db_session
from app.models.conversation import Conversation
from app.models.document import Document
from app.models.enums import DocumentStatus
from app.models.knowledge_base import KnowledgeBase
from app.models.user import User

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


class RecentDocument(BaseModel):
    id: UUID
    knowledge_base_id: UUID
    knowledge_base_name: str
    original_filename: str
    status: DocumentStatus
    created_at: datetime


class DashboardRead(BaseModel):
    knowledge_bases: int
    documents: int
    indexed_chunks: int
    conversations: int
    document_statuses: dict[DocumentStatus, int]
    recent_documents: list[RecentDocument]


@router.get("")
async def get_dashboard(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_active_user)],
) -> DashboardRead:
    counts = await session.execute(
        select(
            select(func.count())
            .select_from(KnowledgeBase)
            .where(KnowledgeBase.owner_id == user.id)
            .scalar_subquery(),
            select(func.count())
            .select_from(Conversation)
            .where(Conversation.user_id == user.id)
            .scalar_subquery(),
        )
    )
    knowledge_bases, conversations = counts.one()
    owned_documents = select(Document).join(KnowledgeBase).where(KnowledgeBase.owner_id == user.id)
    summary = await session.execute(
        owned_documents.with_only_columns(
            Document.status,
            func.count(),
            func.sum(Document.chunk_count),
        ).group_by(Document.status)
    )
    by_status = {status: (count, chunks) for status, count, chunks in summary}
    recent = await session.execute(
        owned_documents.with_only_columns(
            Document.id,
            Document.knowledge_base_id,
            KnowledgeBase.name.label("knowledge_base_name"),
            Document.original_filename,
            Document.status,
            Document.created_at,
        )
        .order_by(Document.created_at.desc(), Document.id.desc())
        .limit(5)
    )
    return DashboardRead(
        knowledge_bases=knowledge_bases,
        documents=sum(count for count, _ in by_status.values()),
        indexed_chunks=by_status.get(DocumentStatus.COMPLETED, (0, 0))[1],
        conversations=conversations,
        document_statuses={status: count for status, (count, _) in by_status.items()},
        recent_documents=[RecentDocument.model_validate(row) for row in recent.mappings()],
    )
