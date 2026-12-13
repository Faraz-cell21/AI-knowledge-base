from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_root_endpoint() -> None:
    response = client.get("/")

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Welcome to Universal AI Knowledge Base API"
    assert data["documentation"] == "/docs"
    assert data["health"] == "/api/v1/health"


def test_health_endpoint() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ok"
    assert data["service"] == "Universal AI Knowledge Base"
    assert data["version"] == "0.1.0"
    assert data["environment"] == "development"


def test_openapi_documentation() -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200

    data = response.json()

    assert data["info"]["title"] == "Universal AI Knowledge Base"
    assert "/api/v1/health" in data["paths"]