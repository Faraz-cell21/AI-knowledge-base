import asyncio

from celery import Celery

from app.core.config import settings
from app.db.session import AsyncSessionLocal, engine
from app.services.ingestion.jobs import process_next_job
from app.services.vector_cleanup import process_vector_cleanup

celery_app = Celery("knowledge_base", broker=settings.redis_url.get_secret_value())
celery_app.conf.update(
    task_default_queue="ingestion",
    task_ignore_result=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    task_soft_time_limit=340,
    task_time_limit=360,
    beat_schedule={
        "process-queued-ingestion": {
            "task": "ingestion.process_next",
            "schedule": 3.0,
            "options": {"expires": 12},
        },
        "process-vector-cleanup": {
            "task": "ingestion.clean_vectors",
            "schedule": 10.0,
            "options": {"expires": 30},
        },
    },
)


async def process_queued_document() -> None:
    try:
        await process_next_job(AsyncSessionLocal)
    finally:
        # Each synchronous Celery task uses its own asyncio event loop.
        await engine.dispose()


@celery_app.task(name="ingestion.process_next")
def process_next() -> None:
    asyncio.run(process_queued_document())


async def clean_deleted_vectors() -> None:
    try:
        async with AsyncSessionLocal() as session:
            await process_vector_cleanup(session)
    finally:
        await engine.dispose()


@celery_app.task(name="ingestion.clean_vectors")
def clean_vectors() -> None:
    asyncio.run(clean_deleted_vectors())
