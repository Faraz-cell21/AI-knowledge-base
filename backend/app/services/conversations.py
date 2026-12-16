import re
from datetime import UTC, datetime
from math import ceil
from uuid import UUID, uuid5

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.conversation import Conversation
from app.models.enums import MessageRole
from app.models.message import Message
from app.schemas.conversation import (
    ConversationCreate,
    ConversationList,
    ConversationRead,
    ConversationTurn,
    MessageCreate,
    MessageList,
)
from app.services.authorization import get_owned_conversation
from app.services.groq import generate_answer
from app.services.retrieval import resolve_knowledge_bases, retrieve

REFERENCE = re.compile(
    r"\b(it|its|they|their|them|this|that|those|these|former|latter|there)\b", re.I
)


def conversation_read(conversation: Conversation) -> ConversationRead:
    return ConversationRead(
        id=conversation.id,
        title=conversation.title,
        knowledge_base_ids=sorted(base.id for base in conversation.knowledge_bases),
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
    )


async def create_conversation(
    session: AsyncSession, user_id: UUID, data: ConversationCreate
) -> ConversationRead:
    bases = await resolve_knowledge_bases(session, user_id, data.knowledge_base_ids)
    conversation = Conversation(user_id=user_id, title=data.title, knowledge_bases=bases)
    session.add(conversation)
    await session.commit()
    await session.refresh(conversation, ["created_at", "updated_at"])
    return conversation_read(conversation)


async def list_conversations(
    session: AsyncSession, user_id: UUID, page: int, page_size: int
) -> ConversationList:
    filters = [Conversation.user_id == user_id]
    total = (
        await session.scalar(select(func.count()).select_from(Conversation).where(*filters)) or 0
    )
    rows = await session.scalars(
        select(Conversation)
        .options(selectinload(Conversation.knowledge_bases))
        .where(*filters)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return ConversationList(
        items=[conversation_read(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=ceil(total / page_size),
    )


async def list_messages(
    session: AsyncSession,
    user_id: UUID,
    conversation_id: UUID,
    limit: int,
    before_sequence: int | None,
) -> MessageList:
    await get_owned_conversation(session, user_id, conversation_id)
    statement = select(Message).where(Message.conversation_id == conversation_id)
    if before_sequence is not None:
        statement = statement.where(Message.sequence_number < before_sequence)
    rows = list(
        await session.scalars(statement.order_by(Message.sequence_number.desc()).limit(limit + 1))
    )
    return MessageList(
        items=rows[:limit][::-1],
        next_before_sequence=rows[limit - 1].sequence_number if len(rows) > limit else None,
    )


async def add_turn(
    session: AsyncSession, user_id: UUID, conversation_id: UUID, data: MessageCreate
) -> ConversationTurn:
    # Serialize turns within a conversation so each sees the preceding committed turn.
    conversation = await get_owned_conversation(session, user_id, conversation_id, for_update=True)
    user_message_id = uuid5(conversation_id, str(data.request_id)) if data.request_id else None
    if user_message_id is not None:
        existing = await session.get(Message, user_message_id)
        if existing is not None:
            if existing.content != data.content:
                raise HTTPException(status_code=409, detail="The request ID was already used.")
            assistant = await session.scalar(
                select(Message).where(
                    Message.conversation_id == conversation_id,
                    Message.sequence_number == existing.sequence_number + 1,
                )
            )
            return ConversationTurn(user_message=existing, assistant_message=assistant)

    recent = list(
        await session.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.sequence_number.desc())
            .limit(6)
        )
    )
    earlier_questions = [
        message.content[:500] for message in reversed(recent) if message.role == MessageRole.USER
    ]
    query = data.content
    if earlier_questions and (REFERENCE.search(query) or len(query.split()) <= 5):
        query = f"{query}\n{earlier_questions[-1]}"

    sources = await retrieve(
        session, user_id, [base.id for base in conversation.knowledge_bases], query, limit=8
    )
    answer = await generate_answer(data.content, sources, earlier_questions)
    sequence = recent[0].sequence_number + 1 if recent else 1
    user_message = Message(
        id=user_message_id,
        conversation_id=conversation_id,
        role=MessageRole.USER,
        content=data.content,
        sequence_number=sequence,
    )
    assistant_message = Message(
        conversation_id=conversation_id,
        role=MessageRole.ASSISTANT,
        content=answer.content,
        sequence_number=sequence + 1,
        citations=[citation.model_dump(mode="json") for citation in answer.citations],
        token_count=answer.token_count,
        message_metadata={"model": answer.model} if answer.model else {},
    )
    conversation.updated_at = datetime.now(UTC)
    session.add_all([user_message, assistant_message])
    await session.commit()
    await session.refresh(user_message)
    await session.refresh(assistant_message)
    return ConversationTurn(user_message=user_message, assistant_message=assistant_message)
