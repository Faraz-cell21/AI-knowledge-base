from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.services.ingestion.chunking import ChunkMetadata


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    knowledge_base_id: UUID
    original_filename: str
    mime_type: str
    file_extension: str
    file_size_bytes: int
    checksum_sha256: str | None
    status: str
    page_count: int | None
    chunk_count: int
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class DocumentList(BaseModel):
    items: list[DocumentRead]
    total: int
    page: int
    page_size: int
    total_pages: int


class DocumentChunkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    chunk_index: int
    text: str
    metadata: ChunkMetadata = Field(validation_alias="chunk_metadata")


class DocumentChunkList(BaseModel):
    items: list[DocumentChunkRead]
    total: int
    page: int
    page_size: int
    total_pages: int
