from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_active_user
from app.db.dependencies import get_db_session
from app.models.user import User
from app.schemas.retrieval import SearchRequest, SearchResponse
from app.services.retrieval import resolve_knowledge_bases, retrieve

router = APIRouter(prefix="/search", tags=["Retrieval"])


@router.post("")
async def search(
    data: SearchRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> SearchResponse:
    bases = await resolve_knowledge_bases(session, current_user.id, data.knowledge_base_ids)
    return SearchResponse(
        items=await retrieve(
            session,
            current_user.id,
            [base.id for base in bases],
            data.query,
            data.limit,
            data.document_ids,
        )
    )
