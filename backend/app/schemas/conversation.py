from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AliasPath, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models.enums import MessageRole
from app.schemas.retrieval import Citation, KnowledgeBaseIds, Question

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
TurnMode = Literal["question", "summary", "compare"]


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
    mode: TurnMode = "question"
    document_ids: list[UUID] = Field(default_factory=list, max_length=50)

    @model_validator(mode="after")
    def validate_scope(self) -> "MessageCreate":
        if len(set(self.document_ids)) != len(self.document_ids):
            raise ValueError("Select each document only once.")
        if self.mode == "summary" and len(self.document_ids) != 1:
            raise ValueError("Select one document to summarize.")
        if self.mode == "compare" and not 2 <= len(self.document_ids) <= 4:
            raise ValueError("Select two to four documents to compare.")
        return self


class ComparisonDocument(BaseModel):
    id: UUID
    filename: str


class ComparisonCell(BaseModel):
    text: str
    citations: list[int]


class ComparisonRow(BaseModel):
    topic: str
    cells: list[ComparisonCell | None]


class Comparison(BaseModel):
    documents: list[ComparisonDocument]
    rows: list[ComparisonRow]


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sequence_number: int
    role: MessageRole
    content: str
    citations: list[Citation]
    token_count: int | None
    created_at: datetime
    document_ids: list[UUID] = Field(
        default_factory=list, validation_alias=AliasPath("message_metadata", "document_ids")
    )
    comparison: Comparison | None = Field(
        default=None, validation_alias=AliasPath("message_metadata", "comparison")
    )


class MessageList(BaseModel):
    items: list[MessageRead]
    next_before_sequence: int | None


class ConversationTurn(BaseModel):
    user_message: MessageRead
    assistant_message: MessageRead
