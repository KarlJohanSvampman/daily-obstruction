from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.core.database import Base, get_db
from app.main import app
from app.models import Conflict, ConflictArticle, ResearchEvidence, Source, SourceArticle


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
        source = Source(name="Example News", feed_url="https://example.test/feed.xml", publisher="Example")
        conflict = Conflict(title="River dispute")
        db.add_all([source, conflict])
        db.flush()
        article = SourceArticle(source_id=source.id, title="Council approves river plan", canonical_url="https://example.test/river-plan", published_at=datetime.now(timezone.utc))
        evidence = ResearchEvidence(conflict_id=conflict.id, category="statistics", claim="The official report records a measured change.", source_title="Official report", source_url="https://example.test/report", publisher="Public authority", reliability=5)
        db.add_all([article, evidence])
        db.flush()
        db.add(ConflictArticle(conflict_id=conflict.id, article_id=article.id))
        db.commit()
        ids = (conflict.id, article.id, evidence.id)
    with TestClient(app) as test_client:
        test_client.test_ids = ids
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_story_lifecycle_preserves_source_attribution_and_revisions(client):
    conflict_id, article_id, evidence_id = client.test_ids
    created = client.post("/stories", json={"conflict_id": conflict_id, "headline": "What the river plan means for residents", "dek": "A sourced look at the council decision.", "editorial_angle": "Compare the stated benefits with documented local effects.", "body_markdown": "## What is known\n\nThe council approved a plan.", "author_name": "Desk"})
    assert created.status_code == 201
    story_id = created.json()["id"]
    assert created.json()["status"] == "draft"
    assert created.json()["revisions"][0]["revision_number"] == 1
    linked = client.post(f"/stories/{story_id}/sources", json={"source_article_id": article_id, "usage_type": "attributes"})
    assert linked.status_code == 201
    assert linked.json()["source_url"] == "https://example.test/river-plan"
    assert isinstance(linked.json()["added_at"], str)
    revisions_after_source = client.get(f"/stories/{story_id}/revisions").json()
    source_snapshot = revisions_after_source[0]["snapshot"]["source_references"][0]
    assert source_snapshot["added_at"].endswith("+00:00")
    evidence_link = client.post(f"/stories/{story_id}/sources", json={"research_evidence_id": evidence_id, "usage_type": "supports"})
    assert evidence_link.status_code == 201
    assert evidence_link.json()["publisher"] == "Public authority"
    updated = client.patch(f"/stories/{story_id}", json={"body_markdown": "Updated with explicit attribution and enough substantive context for a reader to understand the decision, the affected residents, the evidence available, and what remains uncertain.", "change_note": "Clarified attribution"})
    assert updated.status_code == 200
    assert len(updated.json()["revisions"]) == 4
    assert client.post(f"/stories/{story_id}/transition", json={"target_status": "in_review"}).status_code == 200
    assert client.post(f"/stories/{story_id}/transition", json={"target_status": "approved", "reviewer_name": "Editor"}).status_code == 200
    published = client.post(f"/stories/{story_id}/transition", json={"target_status": "published"})
    assert published.status_code == 200
    assert published.json()["published_at"] is not None
    assert client.patch(f"/stories/{story_id}", json={"headline": "A correction"}).status_code == 409
    assert client.post(f"/stories/{story_id}/sources", json={"research_evidence_id": evidence_id}).status_code == 409


def test_story_rejects_sources_not_attached_to_the_conflict(client):
    conflict_id, _, evidence_id = client.test_ids
    story = client.post("/stories", json={"conflict_id": conflict_id, "headline": "A sufficiently long headline"}).json()
    response = client.post(f"/stories/{story['id']}/sources", json={"source_article_id": 99999})
    assert response.status_code == 404
    assert client.post(f"/stories/{story['id']}/sources", json={"research_evidence_id": evidence_id, "source_article_id": 999}).status_code == 422


def test_published_transition_requires_approval_and_revision_history_is_readable(client):
    conflict_id, _, _ = client.test_ids
    story = client.post("/stories", json={"conflict_id": conflict_id, "headline": "Another sufficiently long headline"}).json()
    story_id = story["id"]
    assert client.post(f"/stories/{story_id}/transition", json={"target_status": "published"}).status_code == 409
    revisions = client.get(f"/stories/{story_id}/revisions")
    assert revisions.status_code == 200
    assert revisions.json()[0]["snapshot"]["content"]["headline"] == "Another sufficiently long headline"



def test_publication_readiness_blocks_missing_sources_and_short_copy(client):
    conflict_id, _, _ = client.test_ids
    story = client.post("/stories", json={
        "conflict_id": conflict_id,
        "headline": "A story without a source register",
        "body_markdown": "Too short.",
    }).json()
    story_id = story["id"]
    readiness = client.get(f"/stories/{story_id}/publication-readiness")
    assert readiness.status_code == 200
    assert readiness.json()["ready"] is False
    assert readiness.json()["source_count"] == 0
    assert readiness.json()["body_characters"] < 100

    assert client.post(f"/stories/{story_id}/transition", json={"target_status": "in_review"}).status_code == 200
    approval = client.post(f"/stories/{story_id}/transition", json={
        "target_status": "approved",
        "reviewer_name": "Editor",
    })
    assert approval.status_code == 409
    assert "blocking_issues" in approval.json()["detail"]


def test_publication_requires_named_approval_and_passes_readiness_checks(client):
    conflict_id, article_id, _ = client.test_ids
    story = client.post("/stories", json={
        "conflict_id": conflict_id,
        "headline": "What residents need to know about the river plan",
        "body_markdown": "This report explains the council decision, the stated rationale, the likely effects on residents, the evidence currently available, the limits of that evidence, and the questions that remain open for further investigation.",
    }).json()
    story_id = story["id"]
    assert client.post(f"/stories/{story_id}/sources", json={
        "source_article_id": article_id,
        "usage_type": "attributes",
    }).status_code == 201
    assert client.post(f"/stories/{story_id}/transition", json={"target_status": "in_review"}).status_code == 200
    unnamed = client.post(f"/stories/{story_id}/transition", json={
        "target_status": "approved",
    })
    assert unnamed.status_code == 409
    approved = client.post(f"/stories/{story_id}/transition", json={
        "target_status": "approved",
        "reviewer_name": "Senior editor",
    })
    assert approved.status_code == 200
    readiness = client.get(f"/stories/{story_id}/publication-readiness").json()
    assert readiness["ready"] is True
    assert all(check["passed"] for check in readiness["checks"])
    published = client.post(f"/stories/{story_id}/transition", json={"target_status": "published"})
    assert published.status_code == 200
    assert published.json()["status"] == "published"



def test_publication_readiness_reports_evidence_quality_without_treating_warnings_as_blockers(client):
    conflict_id, article_id, evidence_id = client.test_ids
    story = client.post("/stories", json={
        "conflict_id": conflict_id,
        "headline": "What residents need to know about the river plan",
        "body_markdown": "This report explains the council decision, the stated rationale, the likely effects on residents, the evidence currently available, the limits of that evidence, and the questions that remain open for further investigation.",
    }).json()
    story_id = story["id"]
    client.post(f"/stories/{story_id}/sources", json={
        "source_article_id": article_id,
        "usage_type": "attributes",
    })
    readiness = client.get(f"/stories/{story_id}/publication-readiness").json()
    assert readiness["evidence_profile"] == {
        "source_count": 1,
        "unique_publishers": 1,
        "article_sources": 1,
        "research_sources": 0,
        "usage_counts": {"supports": 0, "attributes": 1, "context": 0, "challenges": 0},
    }
    warning_keys = {item["key"] for item in readiness["quality_warnings"]}
    assert "limited_source_base" in warning_keys
    assert "limited_publisher_diversity" in warning_keys
    assert "no_challenging_evidence" in warning_keys
    # Quality warnings inform the editor but do not silently become hard gates.
    assert readiness["ready"] is False  # named approval is still missing


def test_evidence_quality_warnings_clear_as_source_roles_and_publishers_expand(client):
    conflict_id, article_id, evidence_id = client.test_ids
    story = client.post("/stories", json={
        "conflict_id": conflict_id,
        "headline": "A balanced account of the river plan",
        "body_markdown": "This report explains the decision, the stated rationale, the effects on residents, the evidence available, and the questions that remain open for further investigation.",
    }).json()
    story_id = story["id"]
    client.post(f"/stories/{story_id}/sources", json={"source_article_id": article_id, "usage_type": "supports"})
    client.post(f"/stories/{story_id}/sources", json={"research_evidence_id": evidence_id, "usage_type": "challenges"})
    readiness = client.get(f"/stories/{story_id}/publication-readiness").json()
    assert readiness["evidence_profile"]["source_count"] == 2
    assert readiness["evidence_profile"]["research_sources"] == 1
    assert readiness["evidence_profile"]["usage_counts"]["challenges"] == 1
    assert "limited_source_base" not in {item["key"] for item in readiness["quality_warnings"]}
    assert "no_challenging_evidence" not in {item["key"] for item in readiness["quality_warnings"]}
