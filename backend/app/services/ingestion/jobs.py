import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.document import Document
from app.models.enums import DocumentStatus, IngestionJobStatus
from app.models.ingestion_job import IngestionJob
from app.services.document_storage import resolve_storage_path
from app.services.ingestion.content import ExtractedContent, ExtractionError
from app.services.ingestion.pipeline import extract_document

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
    return Claim(document.id, job.id, token, document.storage_key, document.file_extension)


async def finish_job(
    session: AsyncSession,
    claim: Claim,
    outcome: ExtractedContent | ExtractionError,
) -> bool:
    document = await session.get(Document, claim.document_id, with_for_update=True)
    if document is None or document.storage_key != claim.storage_key:
        return False

    job = await session.get(IngestionJob, claim.job_id)
    if job is None or job.status != PROCESSING or job.task_id != claim.token:
        return False

    now = datetime.now(UTC)

    if isinstance(outcome, ExtractedContent):
        job.status = IngestionJobStatus.COMPLETED
        job.completed_at = now
        job.error_message = None
        document.status = DocumentStatus.COMPLETED
        document.error_message = None
        document.page_count = outcome.page_count
        document.document_metadata = dict(outcome.metadata)
        document.extracted_content = outcome.model_dump(mode="json", exclude_none=True)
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
    """Claim, extract and record one queued job. Returns False when nothing was claimed."""
    async with session_factory() as session:
        claim = await claim_next_job(session)
        await session.commit()

    if claim is None:
        return False

    path = resolve_storage_path(claim.storage_key)

    try:
        outcome: ExtractedContent | ExtractionError = await asyncio.to_thread(
            extract_document, path, claim.extension
        )
    except ExtractionError as error:
        outcome = error
    except Exception:
        logger.exception("Unexpected failure while extracting document %s", claim.document_id)
        outcome = ExtractionError("An unexpected error occurred during extraction.", retryable=True)

    async with session_factory() as session:
        recorded = await finish_job(session, claim, outcome)
        await session.commit()

    if not recorded:
        logger.info("Discarded stale ingestion result for document %s", claim.document_id)

    return True
