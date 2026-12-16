from math import ceil
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.knowledge_base import KnowledgeBase
from app.models.vector_cleanup import VectorCleanup
from app.schemas.knowledge_base import (
    KnowledgeBaseCreate,
    KnowledgeBaseList,
    KnowledgeBaseUpdate,
)
from app.services.authorization import get_owned_knowledge_base
from app.services.document_storage import delete_stored_file


def duplicate_name_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="A knowledge base with this name already exists.",
    )


async def create_knowledge_base(
    session: AsyncSession,
    user_id: UUID,
    data: KnowledgeBaseCreate,
) -> KnowledgeBase:
    knowledge_base = KnowledgeBase(
        owner_id=user_id,
        name=data.name,
        description=data.description,
    )

    session.add(knowledge_base)

    try:
        await session.commit()
        await session.refresh(knowledge_base)
    except IntegrityError as exc:
        await session.rollback()
        raise duplicate_name_error() from exc

    return knowledge_base


async def list_knowledge_bases(
    session: AsyncSession,
    user_id: UUID,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
) -> KnowledgeBaseList:
    filters = [KnowledgeBase.owner_id == user_id]

    if search and search.strip():
        filters.append(KnowledgeBase.name.ilike(f"%{search.strip()}%"))

    count_statement = select(func.count()).select_from(KnowledgeBase).where(*filters)

    total = await session.scalar(count_statement)
    total = total or 0

    statement = (
        select(KnowledgeBase)
        .where(*filters)
        .order_by(
            KnowledgeBase.created_at.desc(),
            KnowledgeBase.id.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    result = await session.execute(statement)
    items = list(result.scalars().all())

    return KnowledgeBaseList(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=ceil(total / page_size) if total else 0,
    )


async def get_knowledge_base(
    session: AsyncSession,
    user_id: UUID,
    knowledge_base_id: UUID,
) -> KnowledgeBase:
    return await get_owned_knowledge_base(
        session=session,
        user_id=user_id,
        knowledge_base_id=knowledge_base_id,
    )


async def update_knowledge_base(
    session: AsyncSession,
    user_id: UUID,
    knowledge_base_id: UUID,
    data: KnowledgeBaseUpdate,
) -> KnowledgeBase:
    knowledge_base = await get_owned_knowledge_base(
        session=session,
        user_id=user_id,
        knowledge_base_id=knowledge_base_id,
    )

    update_data = data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(knowledge_base, field, value)

    try:
        await session.commit()
        await session.refresh(knowledge_base)
    except IntegrityError as exc:
        await session.rollback()
        raise duplicate_name_error() from exc

    return knowledge_base


async def delete_knowledge_base(
    session: AsyncSession,
    user_id: UUID,
    knowledge_base_id: UUID,
) -> None:
    knowledge_base = await get_owned_knowledge_base(
        session=session,
        user_id=user_id,
        knowledge_base_id=knowledge_base_id,
    )

    result = await session.execute(
        select(Document.storage_key).where(Document.knowledge_base_id == knowledge_base_id)
    )
    storage_keys = list(result.scalars().all())

    session.add(VectorCleanup(knowledge_base_id=knowledge_base_id))
    await session.delete(knowledge_base)

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This knowledge base cannot currently be deleted.",
        ) from None

    # Only remove physical files after the database transaction succeeds.
    for storage_key in storage_keys:
        delete_stored_file(storage_key)
