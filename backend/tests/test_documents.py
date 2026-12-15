import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.models  # noqa: F401
from app.db.base import Base
from app.db.dependencies import get_db_session
from app.main import app
from app.models.ingestion_job import IngestionJob
from app.services import document_storage


@pytest.fixture
def client(tmp_path, monkeypatch):
    database_url = f"sqlite+aiosqlite:///{tmp_path / 'document-tests.db'}"
    storage_root = tmp_path / "documents"

    storage_root.mkdir(parents=True)
    monkeypatch.setattr(document_storage, "STORAGE_ROOT", storage_root)

    async def create_test_tables() -> None:
        setup_engine = create_async_engine(
            database_url,
            poolclass=NullPool,
        )

        async with setup_engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        await setup_engine.dispose()

    asyncio.run(create_test_tables())

    engine = create_async_engine(
        database_url,
        poolclass=NullPool,
    )

    session_factory = async_sessionmaker(
        engine,
        expire_on_commit=False,
    )

    async def override_get_db_session():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = override_get_db_session

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def create_authenticated_user(
    client: TestClient,
    email: str = "user@example.com",
) -> dict[str, str]:
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Test User",
        },
    )
    assert registration.status_code == 201

    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": "StrongPassword123!",
        },
    )
    assert login.status_code == 200

    return {
        "Authorization": f"Bearer {login.json()['access_token']}",
    }


def create_knowledge_base(
    client: TestClient,
    headers: dict[str, str],
) -> dict:
    response = client.post(
        "/api/v1/knowledge-bases",
        headers=headers,
        json={
            "name": "Test Knowledge Base",
            "description": "Document upload tests",
        },
    )

    assert response.status_code == 201
    return response.json()


def upload_text_document(
    client: TestClient,
    headers: dict[str, str],
    knowledge_base_id: str,
    filename: str = "notes.txt",
    content: bytes = b"Document content for testing.",
):
    return client.post(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/documents",
        headers=headers,
        files={
            "file": (
                filename,
                content,
                "text/plain",
            )
        },
    )


def test_upload_document(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)

    response = upload_text_document(
        client,
        headers,
        knowledge_base["id"],
    )

    assert response.status_code == 201

    document = response.json()

    assert document["original_filename"] == "notes.txt"
    assert document["file_extension"] == ".txt"
    assert document["mime_type"] == "text/plain"
    assert document["file_size_bytes"] > 0
    assert len(document["checksum_sha256"]) == 64
    assert document["status"] == "queued"
    assert document["knowledge_base_id"] == knowledge_base["id"]


def test_upload_creates_ingestion_job(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)

    response = upload_text_document(
        client,
        headers,
        knowledge_base["id"],
    )

    assert response.status_code == 201

    async def get_jobs() -> list[IngestionJob]:
        database_url = client.app.dependency_overrides[get_db_session]

        async for session in database_url():
            result = await session.execute(select(IngestionJob))
            return list(result.scalars().all())

        return []

    jobs = asyncio.run(get_jobs())

    assert len(jobs) == 1
    assert jobs[0].status.value == "queued"
    assert str(jobs[0].document_id) == response.json()["id"]


def test_list_documents(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)
    knowledge_base_id = knowledge_base["id"]

    first = upload_text_document(
        client,
        headers,
        knowledge_base_id,
        filename="first.txt",
        content=b"First document.",
    )
    second = upload_text_document(
        client,
        headers,
        knowledge_base_id,
        filename="second.txt",
        content=b"Second document.",
    )

    assert first.status_code == 201
    assert second.status_code == 201

    response = client.get(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/documents",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert len(response.json()["items"]) == 2


def test_get_document(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)

    upload_response = upload_text_document(
        client,
        headers,
        knowledge_base["id"],
    )
    document_id = upload_response.json()["id"]

    response = client.get(
        f"/api/v1/knowledge-bases/{knowledge_base['id']}/documents/{document_id}",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["id"] == document_id


def test_download_document(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)
    content = b"Download this document."

    upload_response = upload_text_document(
        client,
        headers,
        knowledge_base["id"],
        content=content,
    )

    document_id = upload_response.json()["id"]

    response = client.get(
        f"/api/v1/knowledge-bases/{knowledge_base['id']}/documents/{document_id}/download",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.content == content
    assert "attachment" in response.headers["content-disposition"]


def test_duplicate_document_is_rejected(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)

    first = upload_text_document(
        client,
        headers,
        knowledge_base["id"],
        content=b"Same document content.",
    )
    second = upload_text_document(
        client,
        headers,
        knowledge_base["id"],
        filename="another-name.txt",
        content=b"Same document content.",
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_same_document_can_exist_in_different_knowledge_bases(
    client: TestClient,
) -> None:
    headers = create_authenticated_user(client)

    first_kb = create_knowledge_base(client, headers)
    second_kb_response = client.post(
        "/api/v1/knowledge-bases",
        headers=headers,
        json={"name": "Second Knowledge Base"},
    )
    assert second_kb_response.status_code == 201

    content = b"Shared content across separate knowledge bases."

    first = upload_text_document(
        client,
        headers,
        first_kb["id"],
        content=content,
    )
    second = upload_text_document(
        client,
        headers,
        second_kb_response.json()["id"],
        content=content,
    )

    assert first.status_code == 201
    assert second.status_code == 201


def test_invalid_pdf_signature_is_rejected(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)

    response = client.post(
        f"/api/v1/knowledge-bases/{knowledge_base['id']}/documents",
        headers=headers,
        files={
            "file": (
                "fake.pdf",
                b"This is not a PDF file.",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400


def test_invalid_json_is_rejected(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)

    response = client.post(
        f"/api/v1/knowledge-bases/{knowledge_base['id']}/documents",
        headers=headers,
        files={
            "file": (
                "broken.json",
                b'{"invalid": ',
                "application/json",
            )
        },
    )

    assert response.status_code == 400


def test_unsupported_extension_is_rejected(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)

    response = client.post(
        f"/api/v1/knowledge-bases/{knowledge_base['id']}/documents",
        headers=headers,
        files={
            "file": (
                "script.exe",
                b"not an allowed file",
                "application/octet-stream",
            )
        },
    )

    assert response.status_code == 400


def test_replace_document(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)
    knowledge_base_id = knowledge_base["id"]

    original = upload_text_document(
        client,
        headers,
        knowledge_base_id,
        content=b"Original contents.",
    )

    assert original.status_code == 201

    original_document = original.json()
    original_storage_key = original_document["id"]

    replacement = client.put(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/documents/{original_document['id']}",
        headers=headers,
        files={
            "file": (
                "replacement.txt",
                b"Replacement contents.",
                "text/plain",
            )
        },
    )

    assert replacement.status_code == 200

    updated = replacement.json()

    assert updated["id"] == original_document["id"]
    assert updated["original_filename"] == "replacement.txt"
    assert updated["checksum_sha256"] != original_document["checksum_sha256"]
    assert updated["status"] == "queued"

    download = client.get(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/documents/{updated['id']}/download",
        headers=headers,
    )

    assert download.status_code == 200
    assert download.content == b"Replacement contents."

    assert original_storage_key


def test_delete_document(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)

    uploaded = upload_text_document(
        client,
        headers,
        knowledge_base["id"],
    )
    document_id = uploaded.json()["id"]

    response = client.delete(
        f"/api/v1/knowledge-bases/{knowledge_base['id']}/documents/{document_id}",
        headers=headers,
    )

    assert response.status_code == 204

    get_response = client.get(
        f"/api/v1/knowledge-bases/{knowledge_base['id']}/documents/{document_id}",
        headers=headers,
    )

    assert get_response.status_code == 404


def test_users_cannot_access_other_users_documents(
    client: TestClient,
) -> None:
    owner_headers = create_authenticated_user(
        client,
        "owner@example.com",
    )
    other_headers = create_authenticated_user(
        client,
        "other@example.com",
    )

    knowledge_base = create_knowledge_base(client, owner_headers)

    uploaded = upload_text_document(
        client,
        owner_headers,
        knowledge_base["id"],
    )
    document_id = uploaded.json()["id"]

    get_response = client.get(
        f"/api/v1/knowledge-bases/{knowledge_base['id']}/documents/{document_id}",
        headers=other_headers,
    )

    download_response = client.get(
        f"/api/v1/knowledge-bases/{knowledge_base['id']}/documents/{document_id}/download",
        headers=other_headers,
    )

    delete_response = client.delete(
        f"/api/v1/knowledge-bases/{knowledge_base['id']}/documents/{document_id}",
        headers=other_headers,
    )

    list_response = client.get(
        f"/api/v1/knowledge-bases/{knowledge_base['id']}/documents",
        headers=other_headers,
    )

    assert get_response.status_code == 404
    assert download_response.status_code == 404
    assert delete_response.status_code == 404
    assert list_response.status_code == 404


def test_document_endpoints_require_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/knowledge-bases/00000000-0000-0000-0000-000000000000/documents")

    assert response.status_code == 401
