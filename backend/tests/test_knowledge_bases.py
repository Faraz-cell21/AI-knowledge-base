import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.models  # noqa: F401
from app.db.base import Base
from app.db.dependencies import get_db_session
from app.main import app


@pytest.fixture
def client(tmp_path):
    database_url = f"sqlite+aiosqlite:///{tmp_path / 'knowledge-base-tests.db'}"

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

    access_token = login.json()["access_token"]

    return {
        "Authorization": f"Bearer {access_token}",
    }


def create_knowledge_base(
    client: TestClient,
    headers: dict[str, str],
    name: str = "Engineering Documentation",
    description: str | None = "Technical documentation",
) -> dict:
    response = client.post(
        "/api/v1/knowledge-bases",
        headers=headers,
        json={
            "name": name,
            "description": description,
        },
    )

    assert response.status_code == 201
    return response.json()


def test_create_knowledge_base(client: TestClient) -> None:
    headers = create_authenticated_user(client)

    knowledge_base = create_knowledge_base(client, headers)

    assert knowledge_base["name"] == "Engineering Documentation"
    assert knowledge_base["description"] == "Technical documentation"
    assert knowledge_base["id"]
    assert knowledge_base["created_at"]
    assert knowledge_base["updated_at"]


def test_list_knowledge_bases(client: TestClient) -> None:
    headers = create_authenticated_user(client)

    create_knowledge_base(client, headers, "First Knowledge Base")
    create_knowledge_base(client, headers, "Second Knowledge Base")

    response = client.get(
        "/api/v1/knowledge-bases",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert data["page"] == 1
    assert data["page_size"] == 20
    assert data["total_pages"] == 1
    assert len(data["items"]) == 2


def test_get_single_knowledge_base(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    created = create_knowledge_base(client, headers)

    response = client.get(
        f"/api/v1/knowledge-bases/{created['id']}",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


def test_update_knowledge_base(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    created = create_knowledge_base(client, headers)

    response = client.patch(
        f"/api/v1/knowledge-bases/{created['id']}",
        headers=headers,
        json={
            "name": "Updated Engineering Knowledge",
            "description": "Updated documentation",
        },
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Engineering Knowledge"
    assert response.json()["description"] == "Updated documentation"


def test_partial_update_knowledge_base(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    created = create_knowledge_base(client, headers)

    response = client.patch(
        f"/api/v1/knowledge-bases/{created['id']}",
        headers=headers,
        json={"description": "Description only"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == created["name"]
    assert response.json()["description"] == "Description only"


def test_delete_knowledge_base(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    created = create_knowledge_base(client, headers)

    delete_response = client.delete(
        f"/api/v1/knowledge-bases/{created['id']}",
        headers=headers,
    )

    assert delete_response.status_code == 204

    get_response = client.get(
        f"/api/v1/knowledge-bases/{created['id']}",
        headers=headers,
    )

    assert get_response.status_code == 404


def test_duplicate_name_is_rejected_for_same_user(
    client: TestClient,
) -> None:
    headers = create_authenticated_user(client)

    create_knowledge_base(
        client,
        headers,
        name="Shared Name",
    )

    response = client.post(
        "/api/v1/knowledge-bases",
        headers=headers,
        json={"name": "Shared Name"},
    )

    assert response.status_code == 409


def test_different_users_can_use_same_knowledge_base_name(
    client: TestClient,
) -> None:
    first_user_headers = create_authenticated_user(
        client,
        "first@example.com",
    )
    second_user_headers = create_authenticated_user(
        client,
        "second@example.com",
    )

    first_response = client.post(
        "/api/v1/knowledge-bases",
        headers=first_user_headers,
        json={"name": "Personal Notes"},
    )

    second_response = client.post(
        "/api/v1/knowledge-bases",
        headers=second_user_headers,
        json={"name": "Personal Notes"},
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 201
    assert first_response.json()["id"] != second_response.json()["id"]


def test_users_cannot_access_each_others_knowledge_bases(
    client: TestClient,
) -> None:
    owner_headers = create_authenticated_user(
        client,
        "owner@example.com",
    )
    other_user_headers = create_authenticated_user(
        client,
        "other@example.com",
    )

    created = create_knowledge_base(
        client,
        owner_headers,
        name="Private Knowledge Base",
    )

    knowledge_base_id = created["id"]

    get_response = client.get(
        f"/api/v1/knowledge-bases/{knowledge_base_id}",
        headers=other_user_headers,
    )

    update_response = client.patch(
        f"/api/v1/knowledge-bases/{knowledge_base_id}",
        headers=other_user_headers,
        json={"name": "Unauthorized Update"},
    )

    delete_response = client.delete(
        f"/api/v1/knowledge-bases/{knowledge_base_id}",
        headers=other_user_headers,
    )

    assert get_response.status_code == 404
    assert update_response.status_code == 404
    assert delete_response.status_code == 404

    # The original owner's resource remains intact.
    owner_response = client.get(
        f"/api/v1/knowledge-bases/{knowledge_base_id}",
        headers=owner_headers,
    )

    assert owner_response.status_code == 200
    assert owner_response.json()["name"] == "Private Knowledge Base"


def test_list_only_returns_current_users_knowledge_bases(
    client: TestClient,
) -> None:
    first_user_headers = create_authenticated_user(
        client,
        "first@example.com",
    )
    second_user_headers = create_authenticated_user(
        client,
        "second@example.com",
    )

    create_knowledge_base(
        client,
        first_user_headers,
        "First User's Data",
    )
    create_knowledge_base(
        client,
        second_user_headers,
        "Second User's Data",
    )

    response = client.get(
        "/api/v1/knowledge-bases",
        headers=first_user_headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["name"] == "First User's Data"


def test_pagination_and_search(client: TestClient) -> None:
    headers = create_authenticated_user(client)

    create_knowledge_base(client, headers, "Python Documentation")
    create_knowledge_base(client, headers, "JavaScript Documentation")
    create_knowledge_base(client, headers, "Python Tutorials")

    pagination_response = client.get(
        "/api/v1/knowledge-bases?page=1&page_size=2",
        headers=headers,
    )

    assert pagination_response.status_code == 200

    pagination_data = pagination_response.json()

    assert pagination_data["total"] == 3
    assert pagination_data["page_size"] == 2
    assert len(pagination_data["items"]) == 2
    assert pagination_data["total_pages"] == 2

    search_response = client.get(
        "/api/v1/knowledge-bases?search=python",
        headers=headers,
    )

    assert search_response.status_code == 200

    search_data = search_response.json()

    assert search_data["total"] == 2
    assert all("python" in item["name"].lower() for item in search_data["items"])


def test_knowledge_base_endpoints_require_authentication(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/knowledge-bases")

    assert response.status_code == 401


def test_empty_update_is_rejected(client: TestClient) -> None:
    headers = create_authenticated_user(client)
    created = create_knowledge_base(client, headers)

    response = client.patch(
        f"/api/v1/knowledge-bases/{created['id']}",
        headers=headers,
        json={},
    )

    assert response.status_code == 422
