from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_active_user
from app.db.dependencies import get_db_session
from app.models.user import User
from app.schemas.document import DocumentChunkList, DocumentList, DocumentRead
from app.services.document_storage import resolve_storage_path
from app.services.documents import (
    delete_document,
    get_document,
    get_document_extraction,
    list_document_chunks,
    list_documents,
    replace_document,
    retry_document_ingestion,
    upload_document,
)
from app.services.ingestion.content import ExtractedContent

router = APIRouter(
    prefix="/knowledge-bases/{knowledge_base_id}/documents",
    tags=["Documents"],
)


@router.post(
    "",
    response_model=DocumentRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload(
    knowledge_base_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    file: Annotated[UploadFile, File()],
) -> DocumentRead:
    return await upload_document(
        session=session,
        user_id=current_user.id,
        knowledge_base_id=knowledge_base_id,
        upload=file,
    )


@router.get(
    "",
    response_model=DocumentList,
)
async def list_all(
    knowledge_base_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DocumentList:
    return await list_documents(
        session=session,
        user_id=current_user.id,
        knowledge_base_id=knowledge_base_id,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{document_id}",
    response_model=DocumentRead,
)
async def get_one(
    knowledge_base_id: UUID,
    document_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> DocumentRead:
    return await get_document(
        session=session,
        user_id=current_user.id,
        knowledge_base_id=knowledge_base_id,
        document_id=document_id,
    )


@router.get(
    "/{document_id}/download",
    response_class=FileResponse,
)
async def download(
    knowledge_base_id: UUID,
    document_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> FileResponse:
    document = await get_document(
        session=session,
        user_id=current_user.id,
        knowledge_base_id=knowledge_base_id,
        document_id=document_id,
    )

    path = resolve_storage_path(document.storage_key)

    if not path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored document file not found.",
        )

    return FileResponse(
        path=path,
        media_type="application/octet-stream",
        filename=document.original_filename,
        content_disposition_type="attachment",
    )


@router.put(
    "/{document_id}",
    response_model=DocumentRead,
)
async def replace(
    knowledge_base_id: UUID,
    document_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    file: Annotated[UploadFile, File()],
) -> DocumentRead:
    return await replace_document(
        session=session,
        user_id=current_user.id,
        knowledge_base_id=knowledge_base_id,
        document_id=document_id,
        upload=file,
    )


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete(
    knowledge_base_id: UUID,
    document_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> Response:
    await delete_document(
        session=session,
        user_id=current_user.id,
        knowledge_base_id=knowledge_base_id,
        document_id=document_id,
    )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{document_id}/content",
    response_model=ExtractedContent,
    response_model_exclude_none=True,
)
async def get_content(
    knowledge_base_id: UUID,
    document_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> ExtractedContent:
    return await get_document_extraction(
        session=session,
        user_id=current_user.id,
        knowledge_base_id=knowledge_base_id,
        document_id=document_id,
    )


@router.get(
    "/{document_id}/chunks",
    response_model=DocumentChunkList,
    response_model_exclude_none=True,
)
async def get_chunks(
    knowledge_base_id: UUID,
    document_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict:
    return await list_document_chunks(
        session, current_user.id, knowledge_base_id, document_id, page, page_size
    )


@router.post(
    "/{document_id}/retry",
    response_model=DocumentRead,
)
async def retry(
    knowledge_base_id: UUID,
    document_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> DocumentRead:
    return await retry_document_ingestion(
        session=session,
        user_id=current_user.id,
        knowledge_base_id=knowledge_base_id,
        document_id=document_id,
    )
