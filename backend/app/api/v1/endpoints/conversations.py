from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_active_user
from app.db.dependencies import get_db_session
from app.models.user import User
from app.schemas.conversation import (
    ConversationCreate,
    ConversationList,
    ConversationRead,
    ConversationTurn,
    ConversationUpdate,
    MessageCreate,
    MessageList,
)
from app.services.authorization import get_owned_conversation
from app.services.conversations import (
    add_turn,
    conversation_read,
    create_conversation,
    list_conversations,
    list_messages,
)

router = APIRouter(prefix="/conversations", tags=["Conversations"])
Session = Annotated[AsyncSession, Depends(get_db_session)]
CurrentUser = Annotated[User, Depends(get_current_active_user)]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create(
    data: ConversationCreate, session: Session, current_user: CurrentUser
) -> ConversationRead:
    return await create_conversation(session, current_user.id, data)


@router.get("")
async def list_all(
    session: Session,
    current_user: CurrentUser,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ConversationList:
    return await list_conversations(session, current_user.id, page, page_size)


@router.get("/{conversation_id}")
async def get_one(
    conversation_id: UUID, session: Session, current_user: CurrentUser
) -> ConversationRead:
    return conversation_read(
        await get_owned_conversation(session, current_user.id, conversation_id)
    )


@router.patch("/{conversation_id}")
async def update(
    conversation_id: UUID, data: ConversationUpdate, session: Session, current_user: CurrentUser
) -> ConversationRead:
    conversation = await get_owned_conversation(
        session, current_user.id, conversation_id, for_update=True
    )
    conversation.title = data.title
    await session.commit()
    await session.refresh(conversation, ["updated_at"])
    return conversation_read(conversation)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete(conversation_id: UUID, session: Session, current_user: CurrentUser) -> Response:
    conversation = await get_owned_conversation(
        session, current_user.id, conversation_id, for_update=True
    )
    await session.delete(conversation)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{conversation_id}/messages")
async def history(
    conversation_id: UUID,
    session: Session,
    current_user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 40,
    before_sequence: Annotated[int | None, Query(ge=1)] = None,
) -> MessageList:
    return await list_messages(session, current_user.id, conversation_id, limit, before_sequence)


@router.post("/{conversation_id}/messages", status_code=status.HTTP_201_CREATED)
async def send(
    conversation_id: UUID, data: MessageCreate, session: Session, current_user: CurrentUser
) -> ConversationTurn:
    return await add_turn(session, current_user.id, conversation_id, data)
