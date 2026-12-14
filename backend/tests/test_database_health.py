from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.dependencies import get_db_session
from app.main import app


async def mock_db_session() -> AsyncGenerator[AsyncSession]:
    session = AsyncMock(spec=AsyncSession)
    session.execute.return_value = None

    yield session


def test_database_health_success() -> None:
    app.dependency_overrides[get_db_session] = mock_db_session

    try:
        with TestClient(app) as client:
            response = client.get("/api/v1/health/database")

        assert response.status_code == 200
        assert response.json() == {
            "status": "ok",
            "database": "connected",
        }

    finally:
        app.dependency_overrides.pop(get_db_session, None)
