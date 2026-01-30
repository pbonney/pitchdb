"""Tests for API endpoints (using httpx test client)."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from pitchdb.api.app import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    return TestClient(app)


def _mock_async_session(*, healthy=True):
    """Build a mock async_session factory for health check tests."""
    mock_session = AsyncMock()  # supports await session.execute(...)
    ctx = MagicMock()
    if healthy:
        ctx.__aenter__ = AsyncMock(return_value=mock_session)
    else:
        ctx.__aenter__ = AsyncMock(side_effect=Exception("connection refused"))
    ctx.__aexit__ = AsyncMock(return_value=False)
    return MagicMock(return_value=ctx)


class TestHealthEndpoint:
    def test_health_no_auth(self, client):
        with patch("pitchdb.api.routers.health.async_session", _mock_async_session()):
            resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}

    def test_health_db_down(self, client):
        with patch(
            "pitchdb.api.routers.health.async_session",
            _mock_async_session(healthy=False),
        ):
            resp = client.get("/health")
        assert resp.status_code == 503
        assert resp.json() == {"status": "unhealthy"}


class TestAuthRequired:
    def test_pitches_requires_auth(self, client):
        resp = client.get("/api/v1/pitches")
        assert resp.status_code == 401

    def test_games_requires_auth(self, client):
        resp = client.get("/api/v1/games")
        assert resp.status_code == 401

    def test_players_requires_auth(self, client):
        resp = client.get("/api/v1/players")
        assert resp.status_code == 401

    def test_status_requires_auth(self, client):
        resp = client.get("/api/v1/status")
        assert resp.status_code == 401


class TestDocsAvailable:
    def test_openapi_schema(self, client):
        resp = client.get("/openapi.json")
        assert resp.status_code == 200
        schema = resp.json()
        assert schema["info"]["title"] == "pitchdb"
        assert "/health" in schema["paths"]
        assert "/api/v1/pitches" in schema["paths"]
        assert "/api/v1/games" in schema["paths"]
        assert "/api/v1/players" in schema["paths"]
