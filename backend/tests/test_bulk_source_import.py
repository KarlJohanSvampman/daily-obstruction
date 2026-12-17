from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app


@pytest.fixture
def bulk_source_client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_bulk_import_creates_feeds_skips_duplicates_and_reports_invalid_items(bulk_source_client):
    items = [
        {"name": "BBC World", "feed_url": "https://feeds.example.org/world.xml", "category": "World"},
        {"name": "BBC World duplicate", "feed_url": "https://feeds.example.org/world.xml", "category": "World"},
        {"name": "Invalid scheme", "feed_url": "file:///etc/passwd"},
    ]
    with patch("app.api._assert_public_feed_url"):
        response = bulk_source_client.post("/sources/bulk", json={"items": items})
    assert response.status_code == 200
    data = response.json()
    assert data["created"] == 1
    assert data["skipped"] == 1
    assert data["invalid_count"] == 1
    sources = bulk_source_client.get("/sources").json()
    assert len(sources) == 1
    assert sources[0]["name"] == "BBC World"


def test_bulk_import_rejects_empty_or_oversized_batches(bulk_source_client):
    assert bulk_source_client.post("/sources/bulk", json={"items": []}).status_code == 422
    too_many = [{"name": f"Feed {i}", "feed_url": f"https://feed{i}.example.org/rss"} for i in range(201)]
    assert bulk_source_client.post("/sources/bulk", json={"items": too_many}).status_code == 422
