import re
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.enums import MessageRole
from app.models.message import Message
from app.schemas.conversation import (
    ConversationCreate,
    ConversationRead,
    ConversationTurn,
    MessageCreate,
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


async def add_turn(
    session: AsyncSession, user_id: UUID, conversation_id: UUID, data: MessageCreate
) -> ConversationTurn:
    # Serialize turns within a conversation so each sees the preceding committed turn.
    conversation = await get_owned_conversation(session, user_id, conversation_id, for_update=True)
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
