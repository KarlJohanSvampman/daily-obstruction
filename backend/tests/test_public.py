from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models import Conflict, Edition, Source, SourceArticle, ConflictArticle, Story, StorySource


@pytest.fixture
def public_client():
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
        source = Source(name="Example News", publisher="Example Publisher", feed_url="https://example.test/feed.xml")
        conflict = Conflict(title="River dispute", description="A public description.")
        db.add_all([source, conflict])
        db.flush()
        article = SourceArticle(source_id=source.id, title="Original report", canonical_url="https://example.test/article",
            published_at=datetime.now(timezone.utc))
        db.add(article)
        db.flush()
        db.add(ConflictArticle(conflict_id=conflict.id, article_id=article.id))
        published = Story(conflict_id=conflict.id, headline="What the river dispute means",
            dek="A sourced explanation.", body_markdown="## The facts\n\nThe council voted.",
            status="published", author_name="Desk", published_at=datetime.now(timezone.utc))
        draft = Story(conflict_id=conflict.id, headline="Unpublished investigation",
            body_markdown="Private draft", status="draft")
        db.add_all([published, draft])
        db.flush()
        db.add(StorySource(story_id=published.id, source_article_id=article.id,
            source_label=article.title, source_url=article.canonical_url, publisher="Example Publisher",
            usage_type="supports"))
        edition = Edition(edition_type="daily", period_start=datetime(2026, 12, 15, tzinfo=timezone.utc),
            period_end=datetime(2026, 12, 16, tzinfo=timezone.utc), title="Daily edition",
            summary="One story.", content={"articles_in_period": 1, "outlets_in_period": 1,
                "conflicts_in_period": 1, "most_covered": [], "underreported_signals": [],
                "coverage_note": "Configured feeds only.", "newsworthiness_note": "Separate measure."},
            status="published", published_at=datetime.now(timezone.utc))
        draft_edition = Edition(edition_type="weekly", period_start=datetime(2026, 12, 14, tzinfo=timezone.utc),
            period_end=datetime(2026, 12, 21, tzinfo=timezone.utc), title="Draft edition",
            summary="Not public.", content={}, status="draft")
        db.add_all([edition, draft_edition])
        db.commit()
        ids = {"story": published.id, "draft": draft.id, "edition": edition.id,
            "draft_edition": draft_edition.id, "conflict": conflict.id}
    with TestClient(app) as client:
        client.public_ids = ids
        yield client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_public_story_exposes_only_published_content_and_original_attribution(public_client):
    ids = public_client.public_ids
    response = public_client.get(f"/public/stories/{ids['story']}")
    assert response.status_code == 200
    payload = response.json()
    assert payload["headline"] == "What the river dispute means"
    assert payload["sources"][0]["url"] == "https://example.test/article"
    assert public_client.get(f"/public/stories/{ids['draft']}").status_code == 404
    assert len(public_client.get("/public/stories").json()) == 1


def test_public_edition_hides_drafts(public_client):
    ids = public_client.public_ids
    assert public_client.get(f"/public/editions/{ids['edition']}").status_code == 200
    assert public_client.get(f"/public/editions/{ids['draft_edition']}").status_code == 404
    assert len(public_client.get("/public/editions").json()) == 1


def test_public_conflict_dossier_requires_published_story(public_client):
    ids = public_client.public_ids
    response = public_client.get(f"/public/conflicts/{ids['conflict']}")
    assert response.status_code == 200
    assert response.json()["stories"][0]["headline"] == "What the river dispute means"
    assert response.json()["articles"][0]["url"] == "https://example.test/article"
