from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_active_user
from app.db.dependencies import get_db_session
from app.models.user import User
from app.schemas.conversation import (
    ConversationCreate,
    ConversationRead,
    ConversationTurn,
    MessageCreate,
)
from app.services.conversations import (
    add_turn,
    create_conversation,
)

router = APIRouter(prefix="/conversations", tags=["Conversations"])
Session = Annotated[AsyncSession, Depends(get_db_session)]
CurrentUser = Annotated[User, Depends(get_current_active_user)]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create(
    data: ConversationCreate, session: Session, current_user: CurrentUser
) -> ConversationRead:
    return await create_conversation(session, current_user.id, data)


@router.post("/{conversation_id}/messages", status_code=status.HTTP_201_CREATED)
async def send(
    conversation_id: UUID, data: MessageCreate, session: Session, current_user: CurrentUser
) -> ConversationTurn:
    return await add_turn(session, current_user.id, conversation_id, data)
