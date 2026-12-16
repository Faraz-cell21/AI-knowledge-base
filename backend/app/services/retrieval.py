import asyncio
import logging
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.enums import DocumentStatus
from app.models.knowledge_base import KnowledgeBase
from app.schemas.retrieval import SearchHit
from app.services.authorization import resource_not_found
from app.services.document_evidence import resolve_documents
from app.services.embeddings import EMBEDDING_MODEL, embed_texts
from app.services.reranking import score_passages
from app.services.vector_index import VectorIndex, VectorIndexError, qdrant_client, terms

logger = logging.getLogger(__name__)

STOP_WORDS = frozenset(
    "a an and are as at be by can did do does for from had has have how i in is it its "
    "me of on or our she that the their them there these they this those to was were "
    "what when where which who why will with would you your".split()
)


async def resolve_knowledge_bases(
    session: AsyncSession, user_id: UUID, ids: list[UUID]
) -> list[KnowledgeBase]:
    requested = set(ids)
    rows = await session.scalars(
        select(KnowledgeBase)
        .where(KnowledgeBase.owner_id == user_id, KnowledgeBase.id.in_(requested))
        .order_by(KnowledgeBase.id)
    )
    owned = list(rows)
    if len(owned) != len(requested):
        raise resource_not_found()
    return owned


async def _rerank(hits: list[SearchHit], query: str, limit: int) -> list[SearchHit]:
    scores = None
    if settings.reranker_enabled and len(hits) > 1:
        try:
            scores = await asyncio.to_thread(score_passages, query, [hit.excerpt for hit in hits])
        except Exception:
            logger.warning("Cross-encoder scoring failed; using lexical reranking", exc_info=True)
    query_terms = set(terms(query)) - STOP_WORDS
    ranked = []
    for rank, hit in enumerate(hits):
        text_terms = set(terms(hit.excerpt))
        coverage = len(query_terms & text_terms) / max(1, len(query_terms))
        # Preserve fused ordering while favoring chunks covering query terms.
        score = scores[rank] if scores is not None else 1 / (1 + rank / 10) + 0.35 * coverage
        ranked.append((score, hit, text_terms))
    ranked.sort(key=lambda item: item[0], reverse=True)

    selected: list[SearchHit] = []
    seen: list[tuple[UUID, set[str]]] = []
    # Prefer source diversity, then fill remaining slots in ranked order.
    deferred: list[SearchHit] = []
    for _, hit, text_terms in ranked:
        if any(
            hit.document_id == document_id
            and len(text_terms & other) / max(1, len(text_terms | other)) >= 0.85
            for document_id, other in seen
        ):
            continue
        if sum(item.document_id == hit.document_id for item in selected) >= 2:
            deferred.append(hit)
        else:
            selected.append(hit)
        seen.append((hit.document_id, text_terms))
        if len(selected) == limit:
            break
    return (selected + deferred)[:limit]


async def retrieve(
    session: AsyncSession,
    user_id: UUID,
    knowledge_base_ids: list[UUID],
    query: str,
    limit: int,
    document_ids: list[UUID] | None = None,
) -> list[SearchHit]:
    document_ids = document_ids or []
    if document_ids:
        await resolve_documents(session, user_id, knowledge_base_ids, document_ids)
    if not knowledge_base_ids:
        return []

    scope = [KnowledgeBase.owner_id == user_id, KnowledgeBase.id.in_(knowledge_base_ids)]
    if document_ids:
        scope.append(Document.id.in_(document_ids))

    scope.append(Document.status == DocumentStatus.COMPLETED)
    ready = await session.scalar(select(Document.id).join(KnowledgeBase).where(*scope).limit(1))
    if ready is None:
        return []
    try:
        embedding = (await asyncio.to_thread(embed_texts, [query]))[0]
    except Exception:
        logger.exception("Query embedding failed")
        raise HTTPException(status_code=503, detail="Search is temporarily unavailable.") from None

    keyword_query = " ".join(term for term in terms(query) if term not in STOP_WORDS)
    try:
        async with qdrant_client() as client:
            candidates = await VectorIndex(client).search(
                user_id, knowledge_base_ids, document_ids, keyword_query, embedding, limit * 4
            )
    except VectorIndexError:
        logger.warning("Vector search failed", exc_info=True)
        raise HTTPException(status_code=503, detail="Search is temporarily unavailable.") from None

    if not candidates:
        return []
    rows = await session.execute(
        select(DocumentChunk, Document.knowledge_base_id, Document.original_filename)
        .join(Document)
        .join(KnowledgeBase)
        .where(
            *scope,
            DocumentChunk.id.in_([chunk_id for chunk_id, _ in candidates]),
            DocumentChunk.embedding_model == EMBEDDING_MODEL,
        )
    )
    # Use committed SQL rows as the source of text, permissions and source metadata.
    chunks = {chunk.id: (chunk, kb_id, filename) for chunk, kb_id, filename in rows}
    hits = []
    for chunk_id, score in candidates:
        if chunk_id not in chunks:
            continue
        chunk, kb_id, filename = chunks[chunk_id]
        hits.append(
            SearchHit(
                knowledge_base_id=kb_id,
                document_id=chunk.document_id,
                chunk_id=chunk.id,
                chunk_index=chunk.chunk_index,
                filename=filename,
                excerpt=chunk.text,
                sources=chunk.chunk_metadata["sources"],
                score=score,
            )
        )
    return await _rerank(hits, query, limit)
