import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.models  # noqa: F401
from app.db.base import Base
from app.db.dependencies import get_db_session
from app.main import app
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
