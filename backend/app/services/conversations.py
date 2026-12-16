import json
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
    ComparisonDocument,
    ConversationCreate,
    ConversationList,
    ConversationRead,
    ConversationTurn,
    MessageCreate,
    MessageList,
)
from app.services.authorization import get_owned_conversation
from app.services.document_evidence import require_indexed, resolve_documents, sample_document
from app.services.groq import GeneratedAnswer, generate_answer, generate_comparison, rewrite_query
from app.services.retrieval import resolve_knowledge_bases, retrieve

REFERENCE = re.compile(
    r"\b(it|its|they|their|them|this|that|those|these|former|latter|there|same|both)\b"
    r"|^(and|also|what about|how about)\b",
    re.I,
)
SUMMARY_PASSAGES = 16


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


async def answer_turn(
    session: AsyncSession,
    user_id: UUID,
    base_ids: list[UUID],
    data: MessageCreate,
    recent: list[Message],
) -> GeneratedAnswer:
    if data.mode != "question":
        documents = await resolve_documents(session, user_id, base_ids, data.document_ids)
        require_indexed(documents)
        if data.mode == "summary":
            document = documents[0]
            sources = await sample_document(session, document, SUMMARY_PASSAGES)
            answer = await generate_answer(data.content, sources, [], summary=True)
            if answer.citations and len(sources) < document.chunk_count:
                answer.content += (
                    f"\n\nBased on {len(sources)} excerpts sampled across "
                    f"{document.chunk_count} indexed passages."
                )
            return answer

        comparison_sources = []
        for document in documents:
            matches = await retrieve(
                session, user_id, base_ids, data.content, limit=4, document_ids=[document.id]
            )
            comparison_sources.extend(matches or await sample_document(session, document, 4))
        return await generate_comparison(
            data.content,
            [ComparisonDocument(id=doc.id, filename=doc.original_filename) for doc in documents],
            comparison_sources,
        )

    earlier_questions = [
        message.content[:500] for message in reversed(recent) if message.role == MessageRole.USER
    ]
    query = data.content
    standalone_question = None
    if earlier_questions and (REFERENCE.search(query) or len(query.split()) <= 5):
        recent_turns = [
            {
                "role": message.role.value,
                "content": (
                    json.dumps(message.message_metadata["comparison"])[:750]
                    if "comparison" in message.message_metadata
                    else message.content[:750]
                ),
            }
            for message in reversed(recent)
        ]
        standalone_question = await rewrite_query(query, recent_turns)
        query = standalone_question or f"{query}\n{earlier_questions[-1]}"
    sources = await retrieve(
        session, user_id, base_ids, query, limit=8, document_ids=data.document_ids
    )
    return await generate_answer(
        data.content, sources, earlier_questions, standalone_question=standalone_question
    )


async def add_turn(
    session: AsyncSession, user_id: UUID, conversation_id: UUID, data: MessageCreate
) -> ConversationTurn:
    # Serialize turns within a conversation so each sees the preceding committed turn.
    conversation = await get_owned_conversation(session, user_id, conversation_id, for_update=True)
    scope = {"mode": data.mode, "document_ids": list(map(str, data.document_ids))}
    user_message_id = uuid5(conversation_id, str(data.request_id)) if data.request_id else None
    if user_message_id is not None:
        existing = await session.get(Message, user_message_id)
        if existing is not None:
            saved_scope = {
                "mode": existing.message_metadata.get("mode", "question"),
                "document_ids": existing.message_metadata.get("document_ids", []),
            }
            if existing.content != data.content or saved_scope != scope:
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
    answer = await answer_turn(
        session, user_id, [base.id for base in conversation.knowledge_bases], data, recent
    )
    sequence = recent[0].sequence_number + 1 if recent else 1
    user_message = Message(
        id=user_message_id,
        conversation_id=conversation_id,
        role=MessageRole.USER,
        content=data.content,
        sequence_number=sequence,
        message_metadata=scope,
    )
    metadata = {"model": answer.model} if answer.model else {}
    if answer.comparison is not None:
        metadata["comparison"] = answer.comparison.model_dump(mode="json")
    assistant_message = Message(
        conversation_id=conversation_id,
        role=MessageRole.ASSISTANT,
        content=answer.content,
        sequence_number=sequence + 1,
        citations=[citation.model_dump(mode="json") for citation in answer.citations],
        token_count=answer.token_count,
        message_metadata=metadata,
    )
    conversation.updated_at = datetime.now(UTC)
    session.add_all([user_message, assistant_message])
    await session.commit()
    await session.refresh(user_message)
    await session.refresh(assistant_message)
    return ConversationTurn(user_message=user_message, assistant_message=assistant_message)
