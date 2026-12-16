from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.enums import DocumentStatus
from app.models.knowledge_base import KnowledgeBase
from app.schemas.retrieval import Evidence
from app.services.authorization import resource_not_found


async def resolve_documents(
    session: AsyncSession, user_id: UUID, base_ids: list[UUID], document_ids: list[UUID]
) -> list[Document]:
    rows = await session.scalars(
        select(Document)
        .join(KnowledgeBase)
        .where(
            KnowledgeBase.owner_id == user_id,
            KnowledgeBase.id.in_(base_ids),
            Document.id.in_(document_ids),
        )
    )
    documents = {document.id: document for document in rows}
    if len(documents) != len(set(document_ids)):
        raise resource_not_found()
    return [documents[document_id] for document_id in document_ids]


def require_indexed(documents: list[Document]) -> None:
    if any(doc.status != DocumentStatus.COMPLETED or not doc.chunk_count for doc in documents):
        raise HTTPException(status_code=409, detail="Selected documents must be indexed first.")


async def sample_document(session: AsyncSession, document: Document, limit: int) -> list[Evidence]:
    count = min(document.chunk_count, limit)
    if not count:
        return []
    # Chunk indices are contiguous. Include both ends and sample across the full span.
    indexes = [i * (document.chunk_count - 1) // max(1, count - 1) for i in range(count)]
    rows = await session.execute(
        select(DocumentChunk, Document.original_filename)
        .join(Document)
        .where(
            Document.id == document.id,
            Document.status == DocumentStatus.COMPLETED,
            Document.storage_key == document.storage_key,
            DocumentChunk.chunk_index.in_(indexes),
        )
        .order_by(DocumentChunk.chunk_index)
    )
    return [
        Evidence(
            knowledge_base_id=document.knowledge_base_id,
            document_id=document.id,
            chunk_id=chunk.id,
            chunk_index=chunk.chunk_index,
            filename=filename,
            excerpt=chunk.text,
            sources=chunk.chunk_metadata["sources"],
        )
        for chunk, filename in rows
    ]
