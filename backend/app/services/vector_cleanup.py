import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.vector_cleanup import VectorCleanup
from app.services.vector_index import VectorIndex, VectorIndexError, qdrant_client

logger = logging.getLogger(__name__)


async def process_vector_cleanup(session: AsyncSession) -> None:
    cleanup = await session.scalar(
        select(VectorCleanup)
        .where(VectorCleanup.available_at <= datetime.now(UTC))
        .order_by(VectorCleanup.available_at, VectorCleanup.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if cleanup is None:
        return
    try:
        async with qdrant_client() as client:
            await VectorIndex(client).delete_scope(
                cleanup.knowledge_base_id, cleanup.document_id, cleanup.version
            )
    except VectorIndexError:
        logger.warning("Qdrant cleanup %s will be retried", cleanup.id, exc_info=True)
        cleanup.available_at = datetime.now(UTC) + timedelta(minutes=1)
    else:
        await session.delete(cleanup)
    await session.commit()
