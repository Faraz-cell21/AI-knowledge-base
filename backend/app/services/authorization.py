from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.conversation import Conversation
from app.models.document import Document
from app.models.knowledge_base import KnowledgeBase


def resource_not_found() -> HTTPException:
    # Do not reveal whether another user's resource exists.
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Resource not found.",
    )


async def get_owned_knowledge_base(
    session: AsyncSession,
    user_id: UUID,
    knowledge_base_id: UUID,
) -> KnowledgeBase:
    result = await session.execute(
        select(KnowledgeBase).where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.owner_id == user_id,
        )
    )
    knowledge_base = result.scalar_one_or_none()

    if knowledge_base is None:
        raise resource_not_found()

    return knowledge_base


async def get_owned_document(
    session: AsyncSession,
    user_id: UUID,
    document_id: UUID,
    *,
    for_update: bool = False,
) -> Document:
    statement = (
        select(Document)
        .join(
            KnowledgeBase,
            Document.knowledge_base_id == KnowledgeBase.id,
        )
        .where(
            Document.id == document_id,
            KnowledgeBase.owner_id == user_id,
        )
    )
    if for_update:
        statement = statement.with_for_update(of=Document)
    document = await session.scalar(statement)

    if document is None:
        raise resource_not_found()

    return document


async def get_owned_conversation(
    session: AsyncSession,
    user_id: UUID,
    conversation_id: UUID,
    *,
    for_update: bool = False,
) -> Conversation:
    statement = (
        select(Conversation)
        .options(selectinload(Conversation.knowledge_bases))
        .where(Conversation.id == conversation_id, Conversation.user_id == user_id)
    )
    if for_update:
        statement = statement.with_for_update(of=Conversation)
    conversation = await session.scalar(statement)

    if conversation is None:
        raise resource_not_found()

    return conversation
