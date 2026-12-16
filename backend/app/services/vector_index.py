import re
from collections import Counter
from dataclasses import dataclass
from hashlib import blake2s
from uuid import UUID

import httpx

from app.core.config import settings
from app.services.embeddings import EMBEDDING_DIMENSION, EMBEDDING_MODEL

BATCH_SIZE = 128
WORDS = re.compile(r"[^\W_]+", re.UNICODE)


class VectorIndexError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class VectorChunk:
    id: UUID
    text: str
    embedding: list[float]


def terms(text: str) -> list[str]:
    return WORDS.findall(text.casefold())


def sparse_vector(text: str) -> dict:
    # Stable unsigned 32-bit feature IDs across processes and restarts.
    counts = Counter(
        int.from_bytes(blake2s(term.encode(), digest_size=4).digest(), "big")
        for term in terms(text)
    )
    indices = sorted(counts)
    return {
        "indices": indices,
        "values": [counts[index] / (counts[index] + 1.2) for index in indices],
    }


def _match(field: str, value: str) -> dict:
    return {"key": field, "match": {"value": value}}


class VectorIndex:
    def __init__(self, client: httpx.AsyncClient):
        self.client = client
        self.collection = f"/collections/{settings.qdrant_collection}"

    async def _request(self, method: str, path: str, *, allowed=(), **kwargs) -> httpx.Response:
        try:
            response = await self.client.request(method, f"{self.collection}{path}", **kwargs)
            if response.status_code not in allowed:
                response.raise_for_status()
            return response
        except httpx.HTTPError as error:
            raise VectorIndexError("Qdrant request failed.") from error

    async def ensure_collection(self) -> None:
        response = await self._request("GET", "", allowed=(404,))
        if response.status_code == 404:
            await self._request(
                "PUT",
                "",
                allowed=(409,),
                json={
                    "vectors": {"dense": {"size": EMBEDDING_DIMENSION, "distance": "Cosine"}},
                    "sparse_vectors": {"keyword": {"modifier": "idf"}},
                },
            )
            response = await self._request("GET", "")

        try:
            info = response.json()["result"]
            params = info["config"]["params"]
            dense = params["vectors"]["dense"]
            if (
                dense["size"] != EMBEDDING_DIMENSION
                or dense["distance"] != "Cosine"
                or params["sparse_vectors"]["keyword"]["modifier"] != "idf"
            ):
                raise ValueError("Unexpected vector settings.")
            indexes = info["payload_schema"]
        except (KeyError, TypeError, ValueError) as error:
            raise VectorIndexError(
                "The Qdrant collection has incompatible vector settings."
            ) from error

        for field in ("owner_id", "knowledge_base_id", "document_id", "version", "embedding_model"):
            if field not in indexes:
                await self._request(
                    "PUT",
                    "/index",
                    params={"wait": "true"},
                    json={"field_name": field, "field_schema": "keyword"},
                )

    async def index_document(
        self,
        owner_id: UUID,
        knowledge_base_id: UUID,
        document_id: UUID,
        version: str,
        chunks: list[VectorChunk],
    ) -> None:
        await self.ensure_collection()
        # Remove a partial write from a prior attempt before rebuilding this version.
        await self.delete_scope(knowledge_base_id, document_id, version)
        payload = {
            "owner_id": str(owner_id),
            "knowledge_base_id": str(knowledge_base_id),
            "document_id": str(document_id),
            "version": version,
            "embedding_model": EMBEDDING_MODEL,
        }
        for offset in range(0, len(chunks), BATCH_SIZE):
            points = []
            for chunk in chunks[offset : offset + BATCH_SIZE]:
                vectors = {"dense": chunk.embedding}
                keyword = sparse_vector(chunk.text)
                if keyword["indices"]:
                    vectors["keyword"] = keyword
                points.append({"id": str(chunk.id), "vector": vectors, "payload": payload})
            await self._request("PUT", "/points", params={"wait": "true"}, json={"points": points})

    async def delete_scope(
        self, knowledge_base_id: UUID, document_id: UUID | None, version: str | None
    ) -> None:
        filters = [_match("knowledge_base_id", str(knowledge_base_id))]
        if document_id is not None:
            filters.append(_match("document_id", str(document_id)))
        if version is not None:
            filters.append(_match("version", version))
        await self._request(
            "POST",
            "/points/delete",
            allowed=(404,),
            params={"wait": "true"},
            json={"filter": {"must": filters}},
        )

    async def search(
        self,
        owner_id: UUID,
        knowledge_base_ids: list[UUID],
        document_ids: list[UUID],
        query: str,
        embedding: list[float],
        limit: int,
    ) -> list[tuple[UUID, float]]:
        filters = [
            _match("owner_id", str(owner_id)),
            _match("embedding_model", EMBEDDING_MODEL),
            {"key": "knowledge_base_id", "match": {"any": list(map(str, knowledge_base_ids))}},
        ]
        if document_ids:
            filters.append({"key": "document_id", "match": {"any": list(map(str, document_ids))}})
        scope = {"must": filters}
        dense = {
            "query": embedding,
            "using": "dense",
            "filter": scope,
            "limit": limit,
            "score_threshold": settings.rag_dense_score_threshold,
        }
        keyword = sparse_vector(query)
        body = dense
        if keyword["indices"]:
            body = {
                "prefetch": [
                    dense,
                    {"query": keyword, "using": "keyword", "filter": scope, "limit": limit},
                ],
                "query": {"fusion": "rrf"},
                "filter": scope,
                "limit": limit,
            }

        response = await self._request(
            "POST", "/points/query", json={**body, "with_payload": False}
        )
        try:
            return [
                (UUID(point["id"]), float(point["score"]))
                for point in response.json()["result"]["points"]
            ]
        except (KeyError, TypeError, ValueError) as error:
            raise VectorIndexError("Qdrant returned invalid search results.") from error


def qdrant_client() -> httpx.AsyncClient:
    key = settings.qdrant_api_key.get_secret_value() if settings.qdrant_api_key else ""
    return httpx.AsyncClient(
        base_url=settings.qdrant_url,
        headers={"api-key": key} if key else {},
        timeout=settings.qdrant_timeout_seconds,
    )
