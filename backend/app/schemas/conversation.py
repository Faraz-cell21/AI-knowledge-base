from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models.enums import MessageRole
from app.schemas.retrieval import Citation, KnowledgeBaseIds, Question

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class ConversationCreate(BaseModel):
    title: Title = "New conversation"
    knowledge_base_ids: KnowledgeBaseIds


class ConversationUpdate(BaseModel):
    title: Title


class ConversationRead(BaseModel):
    id: UUID
    title: str
    knowledge_base_ids: list[UUID]
    created_at: datetime
    updated_at: datetime


class ConversationList(BaseModel):
    items: list[ConversationRead]
    total: int
    page: int
    page_size: int
    total_pages: int


class MessageCreate(BaseModel):
    content: Question
    request_id: UUID | None = None


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sequence_number: int
    role: MessageRole
    content: str
    citations: list[Citation]
    token_count: int | None
    created_at: datetime


class MessageList(BaseModel):
    items: list[MessageRead]
    next_before_sequence: int | None


class ConversationTurn(BaseModel):
    user_message: MessageRead
    assistant_message: MessageRead
