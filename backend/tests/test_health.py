from unittest.mock import patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app, ready

client = TestClient(app)


def test_liveness_returns_ok():
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "daily-obstruction-api",
    }


def test_readiness_reports_503_when_dependencies_are_unavailable():
    with patch("app.main.engine.connect", side_effect=RuntimeError("database unavailable")):
        with patch("app.main.Redis.from_url", side_effect=RuntimeError("redis unavailable")):
            with pytest.raises(HTTPException) as exc_info:
                ready()

    assert exc_info.value.status_code == 503
    assert exc_info.value.detail == {
        "status": "degraded",
        "checks": {"database": False, "redis": False},
    }
