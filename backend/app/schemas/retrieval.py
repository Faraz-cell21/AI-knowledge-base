from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from app.services.ingestion.chunking import ChunkSource

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2_000)]
KnowledgeBaseIds = Annotated[list[UUID], Field(min_length=1, max_length=25)]


class SearchRequest(BaseModel):
    query: Question
    knowledge_base_ids: KnowledgeBaseIds
    document_ids: list[UUID] = Field(default_factory=list, max_length=50)
    limit: int = Field(default=10, ge=1, le=30)


class Evidence(BaseModel):
    knowledge_base_id: UUID
    document_id: UUID
    chunk_id: UUID
    chunk_index: int
    filename: str
    excerpt: str
    sources: list[ChunkSource]


class SearchHit(Evidence):
    score: float


class SearchResponse(BaseModel):
    items: list[SearchHit]


class Citation(Evidence):
    number: int
