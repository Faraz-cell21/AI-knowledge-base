from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    conversations,
    dashboard,
    documents,
    health,
    knowledge_base,
    search,
)

api_router = APIRouter()

api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(knowledge_base.router)
api_router.include_router(documents.router)

api_router.include_router(search.router)
api_router.include_router(conversations.router)
