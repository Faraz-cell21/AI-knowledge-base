import asyncio
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import update
from test_documents import create_authenticated_user, create_knowledge_base, upload_text_document

from app.db.dependencies import get_db_session
from app.models.document import Document
from app.models.enums import DocumentStatus

DASHBOARD = "/api/v1/dashboard"


def test_dashboard_requires_authentication_and_starts_empty(client: TestClient) -> None:
    assert client.get(DASHBOARD).status_code == 401

    headers = create_authenticated_user(client)
    response = client.get(DASHBOARD, headers=headers)

    assert response.status_code == 200
    assert response.json() == {
        "knowledge_bases": 0,
        "documents": 0,
        "indexed_chunks": 0,
        "conversations": 0,
        "document_statuses": {},
        "recent_documents": [],
    }


def test_dashboard_counts_all_owned_documents_and_limits_recent_items(client: TestClient) -> None:
    owner = create_authenticated_user(client)
    other = create_authenticated_user(client, email="other@example.com")
    owners = [
        (owner, create_knowledge_base(client, owner)),
        (other, create_knowledge_base(client, other)),
    ]
    completed_ids = []
    for headers, base in owners:
        conversation = client.post(
            "/api/v1/conversations",
            headers=headers,
            json={"knowledge_base_ids": [base["id"]]},
        )
        assert conversation.status_code == 201
        for index in range(6):
            response = upload_text_document(
                client,
                headers,
                base["id"],
                content=f"Document {index}".encode(),
            )
            assert response.status_code == 201
            if index == 0:
                completed_ids.append(UUID(response.json()["id"]))

    async def mark_indexed() -> None:
        session_dependency = client.app.dependency_overrides[get_db_session]
        async for session in session_dependency():
            await session.execute(
                update(Document)
                .where(Document.id.in_(completed_ids))
                .values(status=DocumentStatus.COMPLETED, chunk_count=3)
            )
            await session.commit()

    asyncio.run(mark_indexed())

    for headers, base in owners:
        response = client.get(DASHBOARD, headers=headers)
        assert response.status_code == 200
        dashboard = response.json()
        assert dashboard["knowledge_bases"] == 1
        assert dashboard["documents"] == 6
        assert dashboard["indexed_chunks"] == 3
        assert dashboard["conversations"] == 1
        assert dashboard["document_statuses"] == {"completed": 1, "queued": 5}
        recent = dashboard["recent_documents"]
        assert len(recent) == 5
        assert {item["knowledge_base_id"] for item in recent} == {base["id"]}
        assert {item["knowledge_base_name"] for item in recent} == {base["name"]}
        assert [item["created_at"] for item in recent] == sorted(
            (item["created_at"] for item in recent),
            reverse=True,
        )
