import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.dependencies import get_db_session
from app.main import app
from app.models.refresh_token import RefreshToken
from app.models.user import User


@pytest.fixture
def client(tmp_path):
    database_url = f"sqlite+aiosqlite:///{tmp_path / 'auth-tests.db'}"

    async def create_test_tables() -> None:
        setup_engine = create_async_engine(database_url)

        async with setup_engine.begin() as connection:
            await connection.run_sync(User.__table__.create)
            await connection.run_sync(RefreshToken.__table__.create)

        await setup_engine.dispose()

    asyncio.run(create_test_tables())

    engine = create_async_engine(database_url)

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


def register_user(client: TestClient) -> dict:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "test@example.com",
            "password": "StrongPassword123!",
            "full_name": "Test User",
        },
    )
    assert response.status_code == 201
    return response.json()


def login_user(client: TestClient) -> dict:
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "test@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert response.status_code == 200
    return response.json()


def test_user_registration(client: TestClient) -> None:
    user = register_user(client)

    assert user["email"] == "test@example.com"
    assert user["full_name"] == "Test User"
    assert user["is_active"] is True
    assert "hashed_password" not in user
    assert "password" not in user


def test_duplicate_registration_is_rejected(client: TestClient) -> None:
    register_user(client)

    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "TEST@example.com",
            "password": "AnotherStrongPassword123!",
        },
    )

    assert response.status_code == 409


def test_weak_password_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "weak@example.com",
            "password": "short",
        },
    )

    assert response.status_code == 422


def test_login_and_access_protected_profile(client: TestClient) -> None:
    register_user(client)
    tokens = login_user(client)

    assert tokens["token_type"] == "bearer"
    assert tokens["access_token"]
    assert tokens["refresh_token"]
    assert tokens["expires_in"] > 0

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == "test@example.com"


def test_profile_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_invalid_login_is_rejected(client: TestClient) -> None:
    register_user(client)

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "test@example.com",
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401


def test_refresh_token_rotation_and_reuse_detection(
    client: TestClient,
) -> None:
    register_user(client)
    tokens = login_user(client)

    old_refresh_token = tokens["refresh_token"]

    refresh_response = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": old_refresh_token},
    )

    assert refresh_response.status_code == 200

    new_tokens = refresh_response.json()
    assert new_tokens["refresh_token"] != old_refresh_token

    # Reusing the rotated token revokes its entire token family.
    reuse_response = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": old_refresh_token},
    )

    assert reuse_response.status_code == 401

    # The newly issued token is also invalid after family revocation.
    family_revoked_response = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_tokens["refresh_token"]},
    )

    assert family_revoked_response.status_code == 401


def test_logout_revokes_refresh_token(client: TestClient) -> None:
    register_user(client)
    tokens = login_user(client)

    logout_response = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": tokens["refresh_token"]},
    )

    assert logout_response.status_code == 204

    refresh_response = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )

    assert refresh_response.status_code == 401


def test_unknown_refresh_token_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": "this-is-not-a-valid-refresh-token"},
    )

    assert response.status_code == 401
