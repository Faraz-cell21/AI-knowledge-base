from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_active_user
from app.db.dependencies import get_db_session
from app.models.user import User
from app.schemas.knowledge_base import (
    KnowledgeBaseCreate,
    KnowledgeBaseList,
    KnowledgeBaseRead,
    KnowledgeBaseUpdate,
)
from app.services.knowledge_bases import (
    create_knowledge_base,
    delete_knowledge_base,
    get_knowledge_base,
    list_knowledge_bases,
    update_knowledge_base,
)

router = APIRouter(
    prefix="/knowledge-bases",
    tags=["Knowledge Bases"],
)


@router.post(
    "",
    response_model=KnowledgeBaseRead,
    status_code=status.HTTP_201_CREATED,
)
async def create(
    data: KnowledgeBaseCreate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> KnowledgeBaseRead:
    return await create_knowledge_base(
        session=session,
        user_id=current_user.id,
        data=data,
    )


@router.get(
    "",
    response_model=KnowledgeBaseList,
)
async def list_all(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=150)] = None,
) -> KnowledgeBaseList:
    return await list_knowledge_bases(
        session=session,
        user_id=current_user.id,
        page=page,
        page_size=page_size,
        search=search,
    )


@router.get(
    "/{knowledge_base_id}",
    response_model=KnowledgeBaseRead,
)
async def get_one(
    knowledge_base_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> KnowledgeBaseRead:
    return await get_knowledge_base(
        session=session,
        user_id=current_user.id,
        knowledge_base_id=knowledge_base_id,
    )


@router.patch(
    "/{knowledge_base_id}",
    response_model=KnowledgeBaseRead,
)
async def update(
    knowledge_base_id: UUID,
    data: KnowledgeBaseUpdate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> KnowledgeBaseRead:
    return await update_knowledge_base(
        session=session,
        user_id=current_user.id,
        knowledge_base_id=knowledge_base_id,
        data=data,
    )


@router.delete(
    "/{knowledge_base_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete(
    knowledge_base_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> Response:
    await delete_knowledge_base(
        session=session,
        user_id=current_user.id,
        knowledge_base_id=knowledge_base_id,
    )

    return Response(status_code=status.HTTP_204_NO_CONTENT)
