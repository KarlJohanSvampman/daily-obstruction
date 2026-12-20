from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models import Conflict, ConflictArticle, Source, SourceArticle


@pytest.fixture
def client():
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
    with TestingSession() as db:
        source = Source(name="Example", feed_url="https://example.test/feed.xml", publisher="Example")
        conflict = Conflict(title="River basin dispute")
        unrelated = Conflict(title="Separate policy dispute")
        db.add_all([source, conflict, unrelated])
        db.flush()
        article = SourceArticle(
            source_id=source.id, title="Council approves river plan",
            canonical_url="https://example.test/river", summary="A report about the decision.",
            published_at=datetime(2026, 12, 20, tzinfo=timezone.utc),
        )
        other_article = SourceArticle(
            source_id=source.id, title="Separate policy report",
            canonical_url="https://example.test/other", summary="Unrelated report.",
        )
        db.add_all([article, other_article])
        db.flush()
        db.add_all([
            ConflictArticle(conflict_id=conflict.id, article_id=article.id),
            ConflictArticle(conflict_id=unrelated.id, article_id=other_article.id),
        ])
        db.commit()
        ids = (conflict.id, unrelated.id, article.id, other_article.id)

    try:
        with TestClient(app) as test_client:
            test_client.ids = ids
            yield test_client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_create_and_list_source_linked_development(client):
    conflict_id, _, article_id, _ = client.ids
    response = client.post(f"/conflicts/{conflict_id}/developments", json={
        "title": "Council approves the river plan",
        "summary": "The council voted to approve the plan, changing the dispute from proposal to implementation.",
        "development_type": "decision",
        "occurred_at": "2026-12-20T10:00:00Z",
        "article_ids": [article_id],
        "confidence": 0.9,
    })
    assert response.status_code == 201
    created = response.json()
    assert created["status"] == "proposed"
    assert created["development_type"] == "decision"
    assert [item["id"] for item in created["articles"]] == [article_id]

    listed = client.get(f"/conflicts/{conflict_id}/developments")
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["title"] == "Council approves the river plan"


def test_development_cannot_reference_article_from_another_conflict(client):
    conflict_id, _, _, unrelated_article_id = client.ids
    response = client.post(f"/conflicts/{conflict_id}/developments", json={
        "title": "Unlinked claim",
        "summary": "This article belongs to a different tracked conflict.",
        "article_ids": [unrelated_article_id],
    })
    assert response.status_code == 422


def test_editor_can_confirm_or_reject_development(client):
    conflict_id, _, article_id, _ = client.ids
    created = client.post(f"/conflicts/{conflict_id}/developments", json={
        "title": "Negotiations resume",
        "summary": "Representatives returned to negotiations.",
        "development_type": "negotiation",
        "article_ids": [article_id],
    }).json()

    confirmed = client.patch(f"/conflicts/developments/{created['id']}", json={"status": "confirmed"})
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "confirmed"

    rejected = client.patch(f"/conflicts/developments/{created['id']}", json={"status": "rejected"})
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"


def test_development_status_rejects_unknown_values(client):
    conflict_id, _, article_id, _ = client.ids
    created = client.post(f"/conflicts/{conflict_id}/developments", json={
        "title": "Statement issued",
        "summary": "A party issued a statement.",
        "article_ids": [article_id],
    }).json()
    response = client.patch(f"/conflicts/developments/{created['id']}", json={"status": "published"})
    assert response.status_code == 422


from app.conflict_developments import validate_development_output


def test_development_output_only_keeps_known_article_ids_and_safe_values():
    result = validate_development_output({
        "developments": [{
            "title": "Parliament approves emergency measure",
            "summary": "The legislature voted to approve the emergency measure after debate.",
            "development_type": "decision",
            "occurred_at": "2026-12-20T10:00:00Z",
            "article_ids": [7, 999, "8", True, 7],
            "confidence": 0.91,
        }, {"title": "x", "summary": "too short", "article_ids": [7]}],
    }, {7, 8})
    assert len(result) == 1
    assert result[0]["article_ids"] == [7]
    assert result[0]["development_type"] == "decision"
    assert result[0]["confidence"] == 0.91
    assert result[0]["occurred_at"] == datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc)


def test_unknown_type_and_invalid_date_are_downgraded_safely():
    result = validate_development_output({
        "developments": [{
            "title": "Negotiators resume talks",
            "summary": "Representatives returned to negotiations after a pause.",
            "development_type": "prediction", "occurred_at": "not-a-date",
            "article_ids": [3], "confidence": 1.4,
        }],
    }, {3})
    assert result[0]["development_type"] == "other"
    assert result[0]["occurred_at"] is None
    assert result[0]["confidence"] == 1.0
