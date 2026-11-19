"""
Tests for the health endpoint (written in Phase 0, still valid).

Uses FastAPI's TestClient (backed by httpx) to call the /api/v1/health endpoint
without starting a real server or connecting to Neo4j.
"""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_200() -> None:
    """The health endpoint must return HTTP 200."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200


def test_health_returns_healthy_status() -> None:
    """The health endpoint must include status='healthy'."""
    response = client.get("/api/v1/health")
    data = response.json()
    assert data["status"] == "healthy"


def test_health_returns_version() -> None:
    """The health endpoint must include a version string."""
    response = client.get("/api/v1/health")
    data = response.json()
    assert "version" in data
    assert len(data["version"]) > 0
