import asyncio
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import select
from test_documents import create_authenticated_user, create_knowledge_base, upload_text_document
from test_ingestion import document_url, session_factory

from app.core.config import settings
from app.models.vector_cleanup import VectorCleanup
from app.services import groq, retrieval, vector_cleanup
from app.services.embeddings import EMBEDDING_DIMENSION
from app.services.ingestion import jobs

API = "/api/v1"


@pytest.fixture
def providers(monkeypatch):
    points = {}
    calls = []
    completions = []
    state = {"source": 1, "fail_upsert": False, "fail_cleanup": False}

    def qdrant(request):
        body = json.loads(request.content) if request.content else {}
        path = request.url.path
        if request.method == "GET":
            fields = ("owner_id", "knowledge_base_id", "document_id", "version", "embedding_model")
            return httpx.Response(
                200,
                json={
                    "result": {
                        "config": {
                            "params": {
                                "vectors": {
                                    "dense": {"size": EMBEDDING_DIMENSION, "distance": "Cosine"}
                                },
                                "sparse_vectors": {"keyword": {"modifier": "idf"}},
                            }
                        },
                        "payload_schema": dict.fromkeys(fields),
                    }
                },
            )
        if path.endswith("/delete"):
            if state["fail_cleanup"]:
                return httpx.Response(503)
            filters = body["filter"]["must"]
            for point_id, point in list(points.items()):
                if all(point["payload"][f["key"]] == f["match"]["value"] for f in filters):
                    del points[point_id]
            return httpx.Response(200)
        if path.endswith("/query"):
            calls.append(body)
            # Deliberately return stale and foreign IDs to exercise SQL revalidation.
            return httpx.Response(
                200,
                json={"result": {"points": [{"id": point, "score": 0.8} for point in points]}},
            )
        assert request.method == "PUT" and path.endswith("/points")
        assert request.url.params["wait"] == "true"
        for point in body["points"]:
            assert len(point["vector"]["dense"]) == EMBEDDING_DIMENSION
            assert point["vector"]["keyword"]["indices"]
            points[point["id"]] = point
        return httpx.Response(503 if state["fail_upsert"] else 200)

    def completion(request):
        body = json.loads(request.content)
        assert body["response_format"] == {"type": "json_object"}
        prompt = json.loads(body["messages"][1]["content"])
        completions.append(prompt)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "content": json.dumps(
                                {
                                    "parts": [
                                        {
                                            "text": "The project is Atlas.",
                                            "sources": [state["source"]],
                                        }
                                    ],
                                }
                            ),
                        },
                    }
                ],
                "usage": {"completion_tokens": 12},
            },
        )

    def qdrant_client():
        return httpx.AsyncClient(
            base_url="http://qdrant.test", transport=httpx.MockTransport(qdrant)
        )

    def embed(texts):
        return [[1.0] + [0.0] * (EMBEDDING_DIMENSION - 1) for _ in texts]

    monkeypatch.setattr(settings, "groq_api_key", SecretStr("test-key"))
    monkeypatch.setattr(jobs, "embed_texts", embed)
    monkeypatch.setattr(retrieval, "embed_texts", embed)
    for module in (jobs, retrieval, vector_cleanup):
        monkeypatch.setattr(module, "qdrant_client", qdrant_client)
    monkeypatch.setattr(
        groq,
        "AsyncClient",
        lambda **kwargs: httpx.AsyncClient(transport=httpx.MockTransport(completion), **kwargs),
    )
    return points, calls, completions, state


def indexed_document(client, headers, base, content):
    response = upload_text_document(client, headers, base["id"], content=content)
    assert response.status_code == 201
    assert asyncio.run(jobs.process_next_job(session_factory(client)))
    return response.json()


def test_scoped_search_and_grounded_conversation(client, providers):
    points, calls, completions, state = providers
    owner = create_authenticated_user(client)
    outsider = create_authenticated_user(client, "outsider@example.com")
    base = create_knowledge_base(client, owner)
    other_base = create_knowledge_base(client, outsider)
    doc = indexed_document(client, owner, base, b"Project Atlas launches on Monday.")
    foreign = indexed_document(client, outsider, other_base, b"Private Apollo details.")
    assert len(points) == 2

    scope = {"knowledge_base_ids": [base["id"]]}
    search = {"query": "When does Atlas launch?", **scope}
    response = client.post(f"{API}/search", headers=owner, json=search)
    assert response.status_code == 200
    (hit,) = response.json()["items"]
    assert hit["document_id"] == doc["id"]
    assert hit["sources"][0]["location"]["line"] == 1
    query = calls[-1]
    assert query["query"] == {"fusion": "rrf"}
    assert {prefetch["using"] for prefetch in query["prefetch"]} == {"dense", "keyword"}
    assert all(prefetch["filter"] == query["filter"] for prefetch in query["prefetch"])
    assert client.post(f"{API}/search", headers=outsider, json=search).status_code == 404
    filtered = {**search, "document_ids": [foreign["id"]]}
    assert client.post(f"{API}/search", headers=owner, json=filtered).status_code == 404

    response = client.post(f"{API}/conversations", headers=owner, json=scope)
    assert response.status_code == 201
    path = f"{API}/conversations/{response.json()['id']}"
    assert client.get(path, headers=outsider).status_code == 404
    assert client.get(f"{path}/messages", headers=outsider).status_code == 404
    assert client.delete(path, headers=outsider).status_code == 404

    request = {"content": "What project launches Monday?", "request_id": str(uuid4())}
    state["source"] = 2
    assert client.post(f"{path}/messages", headers=owner, json=request).status_code == 502
    assert client.get(f"{path}/messages", headers=owner).json()["items"] == []
    state["source"] = 1
    response = client.post(f"{path}/messages", headers=owner, json=request)
    assert response.status_code == 201, response.text
    turn = response.json()
    assert turn["user_message"]["sequence_number"] == 1
    assistant = turn["assistant_message"]
    assert assistant["sequence_number"] == 2
    assert assistant["content"] == "The project is Atlas. [1]"
    assert assistant["token_count"] == 12
    assert assistant["citations"][0]["chunk_id"] == hit["chunk_id"]
    assert assistant["citations"][0]["excerpt"] == hit["excerpt"]
    assert "Apollo" not in json.dumps(completions[-1])
    assert client.post(f"{path}/messages", headers=owner, json=request).json() == turn
    assert len(completions) == 2

    new_question = {"content": "When does it launch?"}
    assert client.post(f"{path}/messages", headers=owner, json=new_question).status_code == 201
    assert completions[-1]["earlier_questions"] == [request["content"]]
    history = client.get(f"{path}/messages?limit=2", headers=owner).json()
    assert [message["sequence_number"] for message in history["items"]] == [3, 4]
    earlier = client.get(
        f"{path}/messages?before_sequence={history['next_before_sequence']}", headers=owner
    ).json()
    assert [message["sequence_number"] for message in earlier["items"]] == [1, 2]
    response = client.patch(path, headers=owner, json={"title": "Project planning"})
    assert response.json()["title"] == "Project planning"
    assert client.delete(path, headers=owner).status_code == 204
    assert client.get(f"{API}/conversations", headers=owner).json()["total"] == 0


def test_vector_retry_replace_and_delete(client, providers):
    points, _, completions, state = providers
    owner = create_authenticated_user(client)
    base = create_knowledge_base(client, owner)
    state["fail_upsert"] = True
    doc = indexed_document(client, owner, base, b"Project Atlas launches on Monday.")
    url = document_url(base, doc)
    assert client.get(url, headers=owner).json()["status"] == "queued"
    (stale_id,) = points
    state["fail_upsert"] = False
    assert asyncio.run(jobs.process_next_job(session_factory(client)))
    assert client.get(url, headers=owner).json()["status"] == "completed"
    assert set(points) == {stale_id}

    response = client.put(url, headers=owner, files={"file": ("new.txt", b"Project Borealis.")})
    assert response.status_code == 200
    assert asyncio.run(jobs.process_next_job(session_factory(client)))
    assert len(points) == 2
    response = client.post(
        f"{API}/search",
        headers=owner,
        json={"query": "Project", "knowledge_base_ids": [base["id"]]},
    )
    (hit,) = response.json()["items"]
    assert hit["chunk_id"] != stale_id

    async def cleanup():
        async with session_factory(client)() as session:
            await vector_cleanup.process_vector_cleanup(session)

    state["fail_cleanup"] = True
    asyncio.run(cleanup())
    assert len(points) == 2

    async def make_retry_due():
        async with session_factory(client)() as session:
            task = await session.scalar(select(VectorCleanup))
            assert task.available_at > datetime.now(UTC).replace(tzinfo=None)
            task.available_at = datetime.now(UTC) - timedelta(seconds=1)
            await session.commit()

    asyncio.run(make_retry_due())
    state["fail_cleanup"] = False
    asyncio.run(cleanup())
    assert set(points) == {hit["chunk_id"]}
    assert client.delete(url, headers=owner).status_code == 204
    asyncio.run(cleanup())
    assert points == {}

    response = client.post(
        f"{API}/conversations", headers=owner, json={"knowledge_base_ids": [base["id"]]}
    )
    response = client.post(
        f"{API}/conversations/{response.json()['id']}/messages",
        headers=owner,
        json={"content": "What project is planned?"},
    )
    assert response.status_code == 201
    assert response.json()["assistant_message"]["citations"] == []
    assert completions == []
