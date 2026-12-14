import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.dependencies import get_db_session

logger = logging.getLogger(__name__)

router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str


class DatabaseHealthResponse(BaseModel):
    status: str
    database: str


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check API health",
    tags=["Health"],
)
async def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )


@router.get(
    "/health/database",
    response_model=DatabaseHealthResponse,
    summary="Check database connectivity",
    tags=["Health"],
)
async def database_health(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DatabaseHealthResponse:
    try:
        await session.execute(text("SELECT 1"))

    except SQLAlchemyError as exc:
        logger.exception("Database health check failed")

        raise HTTPException(
            status_code=503,
            detail="Database is unavailable",
        ) from exc

    return DatabaseHealthResponse(
        status="ok",
        database="connected",
    )
