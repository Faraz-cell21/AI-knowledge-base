from datetime import UTC, datetime
from math import ceil
from uuid import UUID

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.enums import DocumentStatus, IngestionJobStatus
from app.models.ingestion_job import IngestionJob
from app.models.vector_cleanup import VectorCleanup
from app.services.authorization import (
    get_owned_document,
    get_owned_knowledge_base,
    resource_not_found,
)
from app.services.document_storage import (
    StoredUpload,
    delete_stored_file,
    store_upload,
)
from app.services.ingestion.content import ExtractedContent


def duplicate_document_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="A document with identical contents already exists in this knowledge base.",
    )


async def _check_duplicate(
    session: AsyncSession,
    knowledge_base_id: UUID,
    checksum: str,
    exclude_document_id: UUID | None = None,
) -> None:
    statement = select(Document.id).where(
        Document.knowledge_base_id == knowledge_base_id,
        Document.checksum_sha256 == checksum,
    )

    if exclude_document_id is not None:
        statement = statement.where(Document.id != exclude_document_id)

    existing_id = await session.scalar(statement)

    if existing_id is not None:
        raise duplicate_document_error()


def _create_ingestion_job(document: Document) -> IngestionJob:
    return IngestionJob(
        document=document,
        status=IngestionJobStatus.QUEUED,
        attempts=0,
        max_attempts=3,
    )


async def upload_document(
    session: AsyncSession,
    user_id: UUID,
    knowledge_base_id: UUID,
    upload: UploadFile,
) -> Document:
    await get_owned_knowledge_base(session, user_id, knowledge_base_id)

    stored: StoredUpload | None = None

    try:
        stored = await store_upload(upload)

        await _check_duplicate(
            session,
            knowledge_base_id,
            stored.checksum_sha256,
        )

        document = Document(
            knowledge_base_id=knowledge_base_id,
            uploaded_by_id=user_id,
            original_filename=stored.original_filename,
            storage_key=stored.storage_key,
            mime_type=stored.mime_type,
            file_extension=stored.file_extension,
            file_size_bytes=stored.file_size_bytes,
            checksum_sha256=stored.checksum_sha256,
            status=DocumentStatus.QUEUED,
            chunk_count=0,
            document_metadata={},
        )

        session.add(document)
        session.add(_create_ingestion_job(document))

        await session.commit()
        await session.refresh(document)

        return document

    except IntegrityError as exc:
        await session.rollback()

        if stored is not None:
            delete_stored_file(stored.storage_key)

        raise duplicate_document_error() from exc

    except Exception:
        await session.rollback()

        if stored is not None:
            delete_stored_file(stored.storage_key)

        raise


async def list_documents(
    session: AsyncSession,
    user_id: UUID,
    knowledge_base_id: UUID,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    await get_owned_knowledge_base(session, user_id, knowledge_base_id)

    filters = [Document.knowledge_base_id == knowledge_base_id]

    total = await session.scalar(select(func.count()).select_from(Document).where(*filters))
    total = total or 0

    statement = (
        select(Document)
        .where(*filters)
        .order_by(Document.created_at.desc(), Document.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    result = await session.execute(statement)

    return {
        "items": list(result.scalars().all()),
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": ceil(total / page_size) if total else 0,
    }


async def get_document(
    session: AsyncSession,
    user_id: UUID,
    knowledge_base_id: UUID,
    document_id: UUID,
    *,
    for_update: bool = False,
) -> Document:
    await get_owned_knowledge_base(session, user_id, knowledge_base_id)

    document = await get_owned_document(
        session,
        user_id,
        document_id,
        for_update=for_update,
    )

    if document.knowledge_base_id != knowledge_base_id:
        raise resource_not_found()

    return document


async def replace_document(
    session: AsyncSession,
    user_id: UUID,
    knowledge_base_id: UUID,
    document_id: UUID,
    upload: UploadFile,
) -> Document:
    document = await get_document(
        session,
        user_id,
        knowledge_base_id,
        document_id,
        for_update=True,
    )

    stored: StoredUpload | None = None
    old_storage_key = document.storage_key

    try:
        stored = await store_upload(upload)

        await _check_duplicate(
            session,
            knowledge_base_id,
            stored.checksum_sha256,
            exclude_document_id=document.id,
        )

        now = datetime.now(UTC)

        jobs_result = await session.execute(
            select(IngestionJob).where(
                IngestionJob.document_id == document.id,
                IngestionJob.status.in_(
                    [
                        IngestionJobStatus.QUEUED,
                        IngestionJobStatus.PROCESSING,
                    ]
                ),
            )
        )

        for job in jobs_result.scalars().all():
            job.status = IngestionJobStatus.CANCELLED
            job.completed_at = now

        document.original_filename = stored.original_filename
        document.storage_key = stored.storage_key
        document.mime_type = stored.mime_type
        document.file_extension = stored.file_extension
        document.file_size_bytes = stored.file_size_bytes
        document.checksum_sha256 = stored.checksum_sha256
        document.status = DocumentStatus.QUEUED
        document.page_count = None
        document.chunk_count = 0
        document.error_message = None
        document.document_metadata = {}
        document.extracted_content = None

        session.add(
            VectorCleanup(
                knowledge_base_id=knowledge_base_id,
                document_id=document.id,
                version=old_storage_key,
            )
        )
        await session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
        session.add(_create_ingestion_job(document))

        await session.commit()
        await session.refresh(document)

    except IntegrityError as exc:
        await session.rollback()

        if stored is not None:
            delete_stored_file(stored.storage_key)

        raise duplicate_document_error() from exc

    except Exception:
        await session.rollback()

        if stored is not None:
            delete_stored_file(stored.storage_key)

        raise

    delete_stored_file(old_storage_key)

    return document


async def delete_document(
    session: AsyncSession,
    user_id: UUID,
    knowledge_base_id: UUID,
    document_id: UUID,
) -> None:
    document = await get_document(
        session,
        user_id,
        knowledge_base_id,
        document_id,
        for_update=True,
    )

    storage_key = document.storage_key

    session.add(VectorCleanup(knowledge_base_id=knowledge_base_id, document_id=document.id))
    await session.delete(document)
    await session.commit()

    delete_stored_file(storage_key)


async def get_document_extraction(
    session: AsyncSession,
    user_id: UUID,
    knowledge_base_id: UUID,
    document_id: UUID,
) -> ExtractedContent:
    document = await get_document(
        session,
        user_id,
        knowledge_base_id,
        document_id,
    )

    if document.status != DocumentStatus.COMPLETED or document.extracted_content is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Extracted content is not available while the document is {document.status}.",
        )

    return ExtractedContent.model_validate(document.extracted_content)


async def list_document_chunks(
    session: AsyncSession,
    user_id: UUID,
    knowledge_base_id: UUID,
    document_id: UUID,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    # Keep the document version and total stable while reading its chunk rows.
    document = await get_document(session, user_id, knowledge_base_id, document_id, for_update=True)
    if document.status != DocumentStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Chunks are not available while the document is {document.status}.",
        )

    start = (page - 1) * page_size
    items = []
    if start < document.chunk_count:
        rows = await session.scalars(
            select(DocumentChunk)
            .where(
                DocumentChunk.document_id == document.id,
                DocumentChunk.chunk_index >= start,
                DocumentChunk.chunk_index < start + page_size,
            )
            .order_by(DocumentChunk.chunk_index)
        )
        items = list(rows)
    return {
        "items": items,
        "total": document.chunk_count,
        "page": page,
        "page_size": page_size,
        "total_pages": ceil(document.chunk_count / page_size),
    }


async def retry_document_ingestion(
    session: AsyncSession,
    user_id: UUID,
    knowledge_base_id: UUID,
    document_id: UUID,
) -> Document:
    document = await get_document(
        session,
        user_id,
        knowledge_base_id,
        document_id,
        for_update=True,
    )

    if document.status != DocumentStatus.FAILED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only failed documents can be retried.",
        )

    document.status = DocumentStatus.QUEUED
    document.error_message = None
    session.add(_create_ingestion_job(document))

    await session.commit()
    await session.refresh(document)

    return document
