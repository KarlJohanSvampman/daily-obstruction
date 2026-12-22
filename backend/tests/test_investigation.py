from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models import AuthorityRelationship, Conflict, ConflictArticle, InstitutionalActor, InvestigationJob, PublicationEditionProfile, Source, SourceArticle
from app.investigation import ProviderError, enqueue_investigation, process_one_job, validate_analysis


@pytest.fixture
def investigation_client():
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
        source = Source(name="Example", feed_url="https://example.test/feed.xml", publisher="Example", language="en")
        conflict = Conflict(title="River basin dispute")
        edition = PublicationEditionProfile(country_code="SE", country_name="Sweden", language_code="sv-SE", title="Dagens Obstruktion", slug="sweden", timezone="Europe/Stockholm", institution_sources=[{"name":"Statistics Sweden","url":"https://www.scb.se","category":"statistics"}], enabled=True, is_default=True)
        db.add_all([source, conflict, edition])
        db.flush()
        article = SourceArticle(source_id=source.id, title="Council approves river plan", canonical_url="https://example.test/article", summary="Residents question the impact of the river plan.", published_at=datetime.now(timezone.utc))
        db.add(article)
        db.flush()
        db.add(ConflictArticle(conflict_id=conflict.id, article_id=article.id))
        db.commit()
        ids = (conflict.id, edition.id)
    try:
        with TestClient(app) as client:
            client.test_ids = ids
            client.test_session = TestingSession
            yield client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_enqueue_is_idempotent_and_exposes_provider_unconfigured(investigation_client):
    conflict_id, profile_id = investigation_client.test_ids
    with patch("app.investigation.settings.ai_api_base_url", ""), patch("app.investigation.settings.ai_api_key", ""), patch("app.investigation.settings.ai_model", ""):
        assert investigation_client.get("/investigations/status").json()["provider"]["configured"] is False
        first = investigation_client.post(f"/conflicts/{conflict_id}/investigations?profile_id={profile_id}")
        second = investigation_client.post(f"/conflicts/{conflict_id}/investigations?profile_id={profile_id}")
    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["status"] == "queued"
    assert first.json()["result"] is None


def test_analysis_output_references_only_known_article_and_institution_ids(investigation_client):
    conflict_id, profile_id = investigation_client.test_ids
    from app.core.database import SessionLocal
    # Use the test app's dependency-overridden session through a direct DB session is not needed:
    # validate the schema against an explicit, deterministic input snapshot.
    snapshot = {
        "articles": [{"id": 7, "title": "Original report", "url": "https://example.test/a", "publisher": "Example"}],
        "existing_evidence": [{"id": 12, "source_title": "Official statistics", "source_url": "https://example.test/data", "publisher": "Statistics Office", "category": "statistics", "retrieved_at": "2026-12-19T10:00:00+00:00", "content_hash": "abc"}],
        "edition": {"institution_sources": [{"name": "Statistics Sweden", "url": "https://www.scb.se"}]},
    }
    result = validate_analysis({
        "summary": "Coverage is limited.",
        "claims": [{"text": "The council approved a plan.", "article_ids": [7, 999], "evidence_ids": [12, 999], "caveat": "One report", "verification": {"status": "mixed", "rationale": "The official dataset partly conflicts.", "supporting_article_ids": [7, 999], "contradicting_evidence_ids": [12, 999]}}],
        "omissions": ["No impact data is supplied."],
        "perspectives": ["Residents are not directly quoted."],
        "research_tasks": [{"question": "Find impact data", "institution_names": ["Statistics Sweden", "Invented office"], "why_it_matters": "Quantify impact"}],
        "uncertainties": ["Long-term effects are unknown."],
        "newsworthiness": {"score": 55, "rationale": "Limited evidence."},
    }, snapshot)
    assert result["claims"][0]["article_ids"] == [7]
    assert result["claims"][0]["evidence_ids"] == [12]
    assert result["claims"][0]["verification"]["status"] == "mixed"
    assert result["claims"][0]["verification"]["supporting_article_ids"] == [7]
    assert result["claims"][0]["verification"]["contradicting_evidence_ids"] == [12]
    assert result["evidence_index"][0]["evidence_id"] == 12
    assert result["research_tasks"][0]["institution_names"] == ["Statistics Sweden"]
    assert result["newsworthiness"]["score"] == 55
    assert "not a measure" in result["newsworthiness"]["caveat"]


def test_verification_references_must_belong_to_the_claim(investigation_client):
    snapshot = {
        "articles": [
            {"id": 7, "title": "Claim source", "url": "https://example.test/a", "publisher": "A"},
            {"id": 8, "title": "Unrelated article", "url": "https://example.test/b", "publisher": "B"},
        ],
        "existing_evidence": [
            {"id": 12, "source_title": "Claim evidence", "source_url": "https://example.test/data", "publisher": "Office"},
            {"id": 13, "source_title": "Unrelated evidence", "source_url": "https://example.test/other", "publisher": "Office"},
        ],
        "edition": {"institution_sources": []},
    }
    result = validate_analysis({
        "claims": [
            {
                "text": "Claim with unrelated verification reference.",
                "article_ids": [7],
                "evidence_ids": [12],
                "verification": {
                    "status": "supported",
                    "supporting_article_ids": [8],
                    "supporting_evidence_ids": [13],
                },
            },
            {
                "text": "Claim with linked support and contradiction.",
                "article_ids": [7],
                "evidence_ids": [12],
                "verification": {
                    "status": "mixed",
                    "supporting_article_ids": [7, {"unexpected": "object"}],
                    "contradicting_evidence_ids": [12],
                },
            },
        ],
        "research_tasks": [],
    }, snapshot)

    unrelated, linked = result["claims"]
    assert unrelated["verification"]["status"] == "insufficient"
    assert unrelated["verification"]["supporting_article_ids"] == []
    assert unrelated["verification"]["supporting_evidence_ids"] == []
    assert linked["verification"]["status"] == "mixed"
    assert linked["verification"]["supporting_article_ids"] == [7]
    assert linked["verification"]["contradicting_evidence_ids"] == [12]


def test_process_job_uses_mock_provider_without_network(investigation_client):
    class FakeProvider:
        def analyze(self, snapshot):
            return validate_analysis({
                "summary": "A limited first pass.",
                "claims": [],
                "omissions": [],
                "perspectives": [],
                "research_tasks": [],
                "uncertainties": ["The supplied feed data is incomplete."],
                "newsworthiness": {"score": None, "rationale": "Insufficient evidence."},
            }, snapshot)

    conflict_id, profile_id = investigation_client.test_ids
    queued = investigation_client.post(f"/conflicts/{conflict_id}/investigations?profile_id={profile_id}").json()
    with investigation_client.test_session() as db:
        job = db.get(InvestigationJob, queued["id"])
        process_one_job(db, FakeProvider(), job)
        db.refresh(job)
        assert job.status == "completed"
        assert job.result["summary"] == "A limited first pass."
        assert job.result["newsworthiness"]["score"] is None



def test_new_conflict_automatically_queues_investigation(investigation_client):
    created = investigation_client.post("/conflicts", json={"title": "Newly tracked dispute", "article_ids": []})
    assert created.status_code == 201
    jobs = investigation_client.get(f"/conflicts/{created.json()['id']}/investigations")
    assert jobs.status_code == 200
    assert len(jobs.json()) == 1
    assert jobs.json()[0]["status"] == "queued"


def test_analysis_validates_information_quality_and_builds_traceable_article_draft(investigation_client):
    snapshot = {
        "articles": [{"id": 7, "title": "Original report", "url": "https://example.test/a", "publisher": "Example"}],
        "existing_evidence": [{"id": 12, "source_title": "Official statistics", "source_url": "https://example.test/data", "publisher": "Statistics Office"}],
        "edition": {"institution_sources": []},
    }
    result = validate_analysis({
        "summary": "A sourced summary.", "claims": [], "research_tasks": [],
        "newsworthiness": {"score": 72, "rationale": "Significant consequences."},
        "information_quality": {
            "score": 48, "rationale": "The reporting has gaps.",
            "dimensions": {"factual_support": 4, "perspective_coverage": 2, "context": 3, "source_independence": 1, "specificity": 4, "transparency": 3},
        },
        "article_draft": {
            "headline": "What the river dispute means for residents",
            "dek": "A sourced first assessment.",
            "editorial_angle": "Compare the parties' positions with the evidence.",
            "body_markdown": "## What happened\n\n" + ("The available reporting describes the council decision and the disagreement among affected parties. " * 3),
            "source_article_ids": [7, 999], "research_evidence_ids": [12, 999],
        },
    }, snapshot)
    assert result["newsworthiness"]["score"] == 72
    assert result["information_quality"]["score"] == 48
    assert result["information_quality"]["dimensions"]["source_independence"] == 1
    assert result["article_draft"]["source_article_ids"] == [7]
    assert result["article_draft"]["research_evidence_ids"] == [12]
    assert result["article_draft"]["has_traceable_sources"] is True


def test_completed_investigation_automatically_creates_sourced_story_draft(investigation_client):
    from app.models import Story, StoryRevision, StorySource
    conflict_id, profile_id = investigation_client.test_ids
    queued = investigation_client.post(f"/conflicts/{conflict_id}/investigations?profile_id={profile_id}").json()

    class ArticleProvider:
        def analyze(self, snapshot):
            return validate_analysis({
                "summary": "A sourced first analysis.",
                "claims": [], "omissions": [], "perspectives": [],
                "research_tasks": [], "uncertainties": [],
                "newsworthiness": {"score": 64, "rationale": "The decision has public consequences."},
                "information_quality": {"score": 42, "rationale": "Only one article is available.", "dimensions": {}},
                "article_draft": {
                    "headline": "What the river plan means for residents",
                    "dek": "A first assessment based on available reporting.",
                    "editorial_angle": "Explain the decision and what remains unknown.",
                    "body_markdown": "## The decision\n\n" + ("The supplied report says the council approved a plan. The available material does not yet establish its long-term effects. " * 3),
                    "source_article_ids": [snapshot["articles"][0]["id"]],
                    "research_evidence_ids": [],
                },
            }, snapshot)

    with investigation_client.test_session() as db:
        job = db.get(InvestigationJob, queued["id"])
        process_one_job(db, ArticleProvider(), job)
        db.refresh(job)
        assert job.status == "completed"
        generated = job.result["generated_article"]
        assert generated["status"] == "draft"
        assert generated["editorial_review_required"] is True
        story = db.get(Story, generated["story_id"])
        assert story is not None and story.status == "draft"
        assert story.author_name == "AI Editorial Engine"
        assert len(db.query(StorySource).filter_by(story_id=story.id).all()) == 1
        revision = db.query(StoryRevision).filter_by(story_id=story.id).one()
        assert "AI-generated first draft" in revision.change_note



def test_investigation_executes_named_research_tasks_before_saving_result(investigation_client, monkeypatch):
    from app import institutional_sources
    calls = []
    monkeypatch.setattr(
        institutional_sources, "refresh_institutional_sources",
        lambda db, conflict_id, profile_id, **kwargs: (
            calls.append((conflict_id, profile_id, kwargs)) or {
                "retrieved": 1, "failed": 0, "requested_institutions": kwargs.get("institution_names", []),
            }
        ),
    )
    conflict_id, profile_id = investigation_client.test_ids
    queued = investigation_client.post(f"/conflicts/{conflict_id}/investigations?profile_id={profile_id}").json()

    class TaskProvider:
        def analyze(self, snapshot):
            return validate_analysis({
                "summary": "Primary-source follow-up is needed.",
                "claims": [], "omissions": [], "perspectives": [],
                "research_tasks": [{
                    "question": "What do the official figures show?",
                    "institution_names": ["Statistics Sweden"],
                    "why_it_matters": "The article claims a change in public spending.",
                }],
                "uncertainties": ["Official figures have not yet been retrieved."],
                "newsworthiness": {"score": 55, "rationale": "Public spending has broad consequences."},
            }, snapshot)

    with investigation_client.test_session() as db:
        job = db.get(InvestigationJob, queued["id"])
        process_one_job(db, TaskProvider(), job)
        db.refresh(job)
        assert job.status == "completed"
        assert calls == [(conflict_id, profile_id, {"institution_names": ["Statistics Sweden"]})]
        assert job.result["research_enrichment"]["retrieved"] == 1


def test_new_investigation_updates_existing_untouched_ai_draft(investigation_client):
    from app.models import Story, StoryRevision, StorySource
    conflict_id, profile_id = investigation_client.test_ids
    first = investigation_client.post(f"/conflicts/{conflict_id}/investigations?profile_id={profile_id}").json()

    def provider(headline, body):
        class DraftProvider:
            def analyze(self, snapshot):
                return validate_analysis({
                    "summary": "Updated assessment.",
                    "claims": [], "omissions": [], "perspectives": [],
                    "research_tasks": [], "uncertainties": [],
                    "newsworthiness": {"score": 70, "rationale": "Public consequences."},
                    "article_draft": {
                        "headline": headline, "dek": "Updated dek.",
                        "editorial_angle": "Updated angle.", "body_markdown": body,
                        "source_article_ids": [snapshot["articles"][0]["id"]],
                        "research_evidence_ids": [],
                    },
                }, snapshot)
        return DraftProvider()

    with investigation_client.test_session() as db:
        first_job = db.get(InvestigationJob, first["id"])
        process_one_job(db, provider("Initial river assessment", "Initial sourced body. " * 12), first_job)
        story_id = db.query(Story).one().id
        second_job = InvestigationJob(
            conflict_id=conflict_id, profile_id=profile_id,
            request_hash="second-evidence-pass", status="queued",
            input_snapshot=first_job.input_snapshot,
        )
        db.add(second_job)
        db.commit()
        process_one_job(db, provider("Revised river assessment", "Revised sourced body with new context. " * 12), second_job)
        db.refresh(second_job)
        story = db.get(Story, story_id)
        revisions = db.query(StoryRevision).filter_by(story_id=story_id).order_by(StoryRevision.revision_number).all()
        assert second_job.result["generated_article"]["action"] == "updated"
        assert second_job.result["generated_article"]["revision_number"] == 2
        assert story.headline == "Revised river assessment"
        assert len(db.query(Story).filter_by(conflict_id=conflict_id).all()) == 1
        assert len(revisions) == 2
        assert "evidence update" in revisions[-1].change_note
        assert len(db.query(StorySource).filter_by(story_id=story_id).all()) == 1


def test_new_investigation_does_not_overwrite_human_edited_ai_draft(investigation_client):
    from app.models import Story, StoryRevision
    from app.stories import _record_revision
    conflict_id, profile_id = investigation_client.test_ids
    first = investigation_client.post(f"/conflicts/{conflict_id}/investigations?profile_id={profile_id}").json()

    class DraftProvider:
        def analyze(self, snapshot):
            return validate_analysis({
                "summary": "Initial analysis.",
                "claims": [], "omissions": [], "perspectives": [],
                "research_tasks": [], "uncertainties": [],
                "newsworthiness": {"score": 60, "rationale": "Public interest."},
                "article_draft": {
                    "headline": "Initial river assessment", "dek": "Initial dek.",
                    "editorial_angle": "Initial angle.", "body_markdown": "Initial sourced body. " * 12,
                    "source_article_ids": [snapshot["articles"][0]["id"]],
                    "research_evidence_ids": [],
                },
            }, snapshot)

    with investigation_client.test_session() as db:
        first_job = db.get(InvestigationJob, first["id"])
        process_one_job(db, DraftProvider(), first_job)
        story = db.query(Story).one()
        story.headline = "Human-edited headline"
        _record_revision(db, story, "Editor", "Human editorial changes")
        second_job = InvestigationJob(
            conflict_id=conflict_id, profile_id=profile_id,
            request_hash="human-edit-protection-pass", status="queued",
            input_snapshot=first_job.input_snapshot,
        )
        db.add(second_job)
        db.commit()
        process_one_job(db, DraftProvider(), second_job)
        db.refresh(second_job)
        db.refresh(story)
        assert story.headline == "Human-edited headline"
        assert second_job.result["generated_article"]["action"] == "not_updated"
        assert "editorial changes" in second_job.result["generated_article"]["reason"]
        assert db.query(StoryRevision).filter_by(story_id=story.id).count() == 2


def test_authority_investigation_validates_actor_relationship_and_evidence_references():
    snapshot = {
        "articles": [{"id": 7, "title": "Council report", "url": "https://example.test/a", "publisher": "Example"}],
        "existing_evidence": [{"id": 12, "source_title": "Statute", "source_url": "https://example.test/law", "publisher": "Parliament"}],
        "existing_authority_map": {"actors": [{"id": 3, "name": "City Council", "actor_type": "government_body"}], "relationships": []},
        "edition": {"institution_sources": []},
    }
    result = validate_analysis({
        "claims": [], "research_tasks": [],
        "authority_investigation": {
            "actors": [
                {"name": "City Council", "existing_actor_id": 3, "actor_type": "government_body", "article_ids": [7, 999]},
                {"name": "River Authority", "actor_type": "public_institution", "evidence_ids": [12, 999]},
                {"name": "Invented actor", "existing_actor_id": 999, "article_ids": [999]},
            ],
            "relationships": [
                {"source_actor": "City Council", "target_actor": "River Authority", "relationship_type": "appoints",
                 "status": "established", "description": "Council appoints board members.", "article_ids": [7, 999], "evidence_ids": [12]},
                {"source_actor": "City Council", "target_actor": "Unknown actor", "relationship_type": "owns", "status": "established"},
                {"source_actor": "River Authority", "target_actor": "River Authority", "relationship_type": "regulates", "status": "established"},
            ],
            "decision_owner": "City Council", "responsible_actors": ["City Council", "Unknown actor"],
            "practical_agents": ["River Authority"], "actual_action": "A plan was approved.",
            "consequences": ["A permit process changes."], "open_questions": ["Was the decision challenged?"],
            "research_gaps": ["The appointment procedure needs primary-source confirmation."],
        },
    }, snapshot)
    authority = result["authority_investigation"]
    assert [a["name"] for a in authority["actors"]] == ["City Council", "River Authority", "Invented actor"]
    assert authority["actors"][0]["existing_actor_id"] == 3
    assert authority["actors"][0]["article_ids"] == [7]
    assert authority["actors"][1]["evidence_ids"] == [12]
    assert len(authority["relationships"]) == 1
    assert authority["relationships"][0]["status"] == "established"
    assert authority["relationships"][0]["article_ids"] == [7]
    assert authority["relationships"][0]["evidence_ids"] == [12]
    assert authority["responsible_actors"] == ["City Council"]
    assert authority["practical_agents"] == ["River Authority"]
    assert authority["research_gaps"] == ["The appointment procedure needs primary-source confirmation."]


def test_build_snapshot_includes_existing_conflict_authority_map(investigation_client):
    from app.investigation import build_snapshot
    conflict_id, profile_id = investigation_client.test_ids
    with investigation_client.test_session() as db:
        actor = InstitutionalActor(conflict_id=conflict_id, name="Municipal Council", actor_type="government_body")
        db.add(actor)
        db.flush()
        target = InstitutionalActor(conflict_id=conflict_id, name="Water Agency", actor_type="public_institution")
        db.add(target)
        db.flush()
        db.add(AuthorityRelationship(
            conflict_id=conflict_id, source_actor_id=actor.id, target_actor_id=target.id,
            relationship_type="funds", status="claimed", description="Council is said to fund the agency.",
            scope="Regional water services",
        ))
        db.commit()
        snapshot = build_snapshot(db, conflict_id, profile_id)
    assert [item["name"] for item in snapshot["existing_authority_map"]["actors"]] == ["Municipal Council", "Water Agency"]
    assert snapshot["existing_authority_map"]["relationships"][0]["status"] == "claimed"
