import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4, uuid5

from sqlalchemy import and_, delete, func, insert, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.enums import DocumentStatus, IngestionJobStatus
from app.models.ingestion_job import IngestionJob
from app.models.knowledge_base import KnowledgeBase
from app.services.document_storage import resolve_storage_path
from app.services.embeddings import EMBEDDING_MODEL, embed_texts
from app.services.ingestion.chunking import ChunkMetadata, TextChunk, chunk_content
from app.services.ingestion.content import ExtractedContent, ExtractionError
from app.services.ingestion.pipeline import extract_document
from app.services.vector_index import VectorChunk, VectorIndex, VectorIndexError, qdrant_client

logger = logging.getLogger(__name__)

JOB_LEASE = timedelta(minutes=7)
QUEUED = IngestionJobStatus.QUEUED
PROCESSING = IngestionJobStatus.PROCESSING


@dataclass(frozen=True, slots=True)
class Claim:
    document_id: UUID
    job_id: UUID
    token: str
    storage_key: str
    extension: str
    extracted_content: dict[str, Any] | None = None


@dataclass(slots=True)
class IngestionResult:
    content: ExtractedContent
    chunks: list[TextChunk]
    embeddings: list[list[float]]


def _ingest(claim: Claim) -> IngestionResult:
    if claim.extracted_content is None:
        content = extract_document(resolve_storage_path(claim.storage_key), claim.extension)
    else:
        content = ExtractedContent.model_validate(claim.extracted_content)
    chunks = chunk_content(content)
    if not chunks:
        raise ExtractionError("No readable content was found in the document.")
    try:
        embeddings = embed_texts([chunk.text for chunk in chunks])
    except Exception as error:
        logger.exception("Failed to embed chunks for document %s", claim.document_id)
        raise ExtractionError("Local embedding failed.", retryable=True) from error
    return IngestionResult(content, chunks, embeddings)


async def claim_next_job(session: AsyncSession) -> Claim | None:
    now = datetime.now(UTC)
    expired_before = now - JOB_LEASE
    eligible = or_(
        IngestionJob.status == QUEUED,
        and_(
            IngestionJob.status == PROCESSING,
            IngestionJob.started_at <= expired_before,
        ),
    )
    # Lock the parent first, as document replacement/deletion and job completion do.
    rows = await session.execute(
        select(Document.id, IngestionJob.id)
        .join(IngestionJob, IngestionJob.document_id == Document.id)
        .where(eligible)
        .order_by(
            func.coalesce(IngestionJob.started_at, IngestionJob.created_at),
            IngestionJob.id,
        )
        .limit(1)
        .with_for_update(of=Document, skip_locked=True)
    )
    candidate = rows.one_or_none()
    if candidate is None:
        return None

    document = await session.get(Document, candidate[0])
    job = await session.scalar(
        select(IngestionJob).where(IngestionJob.id == candidate[1], eligible)
    )
    if document is None or job is None:
        return None

    if job.attempts >= job.max_attempts:
        job.status = IngestionJobStatus.FAILED
        job.completed_at = now
        job.error_message = "Ingestion stopped before finishing its final attempt."
        document.status = DocumentStatus.FAILED
        document.error_message = job.error_message
        return None

    token = str(uuid4())
    job.status = PROCESSING
    job.task_id = token
    job.attempts += 1
    job.started_at = now
    job.completed_at = None
    job.error_message = None
    document.status = DocumentStatus.PROCESSING
    document.error_message = None
    return Claim(
        document.id,
        job.id,
        token,
        document.storage_key,
        document.file_extension,
        document.extracted_content,
    )


async def finish_job(
    session: AsyncSession,
    claim: Claim,
    outcome: IngestionResult | ExtractionError,
) -> bool:
    document = await session.get(Document, claim.document_id, with_for_update=True)
    if document is None or document.storage_key != claim.storage_key:
        return False

    job = await session.get(IngestionJob, claim.job_id)
    if job is None or job.status != PROCESSING or job.task_id != claim.token:
        return False

    now = datetime.now(UTC)

    if isinstance(outcome, IngestionResult):
        content = outcome.content
        existing_ids = {}
        if claim.extracted_content is not None:
            rows = await session.execute(
                select(DocumentChunk.id, DocumentChunk.chunk_index, DocumentChunk.text).where(
                    DocumentChunk.document_id == document.id
                )
            )
            existing_ids = {(index, text): chunk_id for chunk_id, index, text in rows}
        vectors = [
            VectorChunk(
                existing_ids.get((index, chunk.text))
                or uuid5(document.id, f"{claim.storage_key}:{index}"),
                chunk.text,
                embedding,
            )
            for index, (chunk, embedding) in enumerate(
                zip(outcome.chunks, outcome.embeddings, strict=True)
            )
        ]
        owner_id = await session.scalar(
            select(KnowledgeBase.owner_id).where(KnowledgeBase.id == document.knowledge_base_id)
        )
        if owner_id is None:
            return False
        try:
            async with qdrant_client() as client:
                await VectorIndex(client).index_document(
                    owner_id, document.knowledge_base_id, document.id, claim.storage_key, vectors
                )
        except VectorIndexError:
            logger.warning("Failed to index document %s", document.id, exc_info=True)
            outcome = ExtractionError("Vector indexing failed.", retryable=True)

    if isinstance(outcome, IngestionResult):
        await session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
        await session.execute(
            insert(DocumentChunk),
            [
                {
                    "id": vector.id,
                    "document_id": document.id,
                    "chunk_index": index,
                    "text": vector.text,
                    "embedding": vector.embedding,
                    "embedding_model": EMBEDDING_MODEL,
                    "chunk_metadata": ChunkMetadata(
                        parser=content.parser,
                        filename=document.original_filename,
                        mime_type=document.mime_type,
                        title=content.metadata.get("title"),
                        character_count=len(chunk.text),
                        ocr=any(source.ocr for source in chunk.sources),
                        sources=chunk.sources,
                    ).model_dump(mode="json", exclude_none=True),
                }
                for index, (chunk, vector) in enumerate(zip(outcome.chunks, vectors, strict=True))
            ],
        )
        job.status = IngestionJobStatus.COMPLETED
        job.completed_at = now
        job.error_message = None
        document.status = DocumentStatus.COMPLETED
        document.error_message = None
        document.page_count = content.page_count
        document.chunk_count = len(outcome.chunks)
        document.document_metadata = dict(content.metadata)
        document.extracted_content = content.model_dump(mode="json", exclude_none=True)
        return True

    message = str(outcome)

    if outcome.retryable and job.attempts < job.max_attempts:
        # Back to the queue; started_at keeps it behind jobs that have not been tried yet.
        job.status = QUEUED
        job.task_id = None
        job.error_message = message
        document.status = DocumentStatus.QUEUED
        return True

    job.status = IngestionJobStatus.FAILED
    job.completed_at = now
    job.error_message = message
    document.status = DocumentStatus.FAILED
    document.error_message = message
    return True


async def process_next_job(session_factory: async_sessionmaker[AsyncSession]) -> bool:
    """Claim and process one queued job. Returns False when nothing was claimed."""
    async with session_factory() as session:
        claim = await claim_next_job(session)
        await session.commit()

    if claim is None:
        return False

    try:
        outcome: IngestionResult | ExtractionError = await asyncio.to_thread(_ingest, claim)
    except ExtractionError as error:
        outcome = error
    except Exception:
        logger.exception("Unexpected failure while ingesting document %s", claim.document_id)
        outcome = ExtractionError("An unexpected error occurred during ingestion.", retryable=True)

    async with session_factory() as session:
        recorded = await finish_job(session, claim, outcome)
        await session.commit()

    if not recorded:
        logger.info("Discarded stale ingestion result for document %s", claim.document_id)

    return True
