from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models import Conflict, ConflictArticle, InvestigationJob, PublicationEditionProfile, ResearchTaskAttempt, Source, SourceArticle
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
        "research_tasks": [{"question": "Find impact data", "institution_names": ["Statistics Sweden", "Invented office"], "source_type": "official_statistics", "search_terms": ["municipal river plan spending"], "why_it_matters": "Quantify impact"}],
        "uncertainties": ["Long-term effects are unknown."],
        "newsworthiness": {"score": 55, "rationale": "Limited evidence."},
    }, snapshot)
    assert result["research_tasks"][0]["institution_names"] == ["Statistics Sweden", "Invented office"]
    assert result["research_tasks"][0]["source_type"] == "official_statistics"
    assert result["research_tasks"][0]["search_terms"] == ["municipal river plan spending"]
    assert result["claims"][0]["article_ids"] == [7]
    assert result["claims"][0]["evidence_ids"] == [12]
    assert result["claims"][0]["verification"]["status"] == "mixed"
    assert result["claims"][0]["verification"]["supporting_article_ids"] == [7]
    assert result["claims"][0]["verification"]["contradicting_evidence_ids"] == [12]
    assert result["evidence_index"][0]["evidence_id"] == 12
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
    assert result["editorial_relevance"]["action_status"] == "unknown"
    assert result["editorial_relevance"]["research_completeness"] == "insufficient"
    malformed = validate_analysis({
        "claims": [], "research_tasks": [],
        "editorial_relevance": {"action_status": [], "research_completeness": {}},
    }, snapshot)
    assert malformed["editorial_relevance"]["action_status"] == "unknown"
    assert malformed["editorial_relevance"]["research_completeness"] == "insufficient"
    populated = validate_analysis({
        "claims": [], "research_tasks": [],
        "editorial_relevance": {
            "action_status": "announced", "research_completeness": "partial",
            "confidence": 0.7, "coverage_gaps": ["No primary decision record supplied."],
        },
    }, snapshot)
    assert populated["editorial_relevance"]["action_status"] == "announced"
    assert populated["editorial_relevance"]["research_completeness"] == "partial"
    assert populated["editorial_relevance"]["coverage_gaps"] == ["No primary decision record supplied."]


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




def test_feed_articles_discover_conflict_and_produce_editorial_draft(investigation_client, monkeypatch):
    """Exercise the handoff from already-ingested feed items through discovery to a sourced draft."""
    from app import investigation
    from app.conflicts import auto_discover_conflicts
    from app.models import Story, StorySource

    monkeypatch.setattr(investigation, "provider_status", lambda: {
        "configured": False, "provider": None, "model": None, "message": "Test discovery fallback.",
    })
    conflict_id, profile_id = investigation_client.test_ids

    with investigation_client.test_session() as db:
        first_source = db.query(Source).filter_by(name="Example").one()
        second_source = Source(
            name="Second Outlet", publisher="Second Publisher",
            feed_url="https://second.test/feed.xml", language="en",
        )
        db.add(second_source)
        db.flush()
        first_article = SourceArticle(
            source_id=first_source.id,
            title="Council approves contested river allocation plan",
            canonical_url="https://example.test/river-plan",
            summary="The council approves a river allocation plan amid objections from residents.",
            published_at=datetime.now(timezone.utc),
        )
        second_article = SourceArticle(
            source_id=second_source.id,
            title="Residents challenge council river allocation plan",
            canonical_url="https://second.test/river-plan",
            summary="Residents challenge the council's river allocation plan and its consequences.",
            published_at=datetime.now(timezone.utc),
        )
        db.add_all([first_article, second_article])
        db.commit()

        discovered = auto_discover_conflicts(db)
        assert discovered == 1
        provisional = db.query(Conflict).filter(Conflict.status == "review").one()
        job = db.query(InvestigationJob).filter_by(
            conflict_id=provisional.id, profile_id=profile_id,
        ).one()
        assert job.status == "queued"
        assert len(job.input_snapshot["articles"]) == 2

        class DraftProvider:
            def analyze(self, snapshot):
                return validate_analysis({
                    "summary": "Two independent reports describe a consequential local dispute.",
                    "claims": [], "omissions": ["The primary decision record is not yet available."],
                    "perspectives": ["The council and affected residents are both represented in the feed coverage."],
                    "research_tasks": [], "uncertainties": ["The legal basis remains unverified."],
                    "newsworthiness": {"score": 62, "rationale": "The dispute may affect local water allocation."},
                    "article_draft": {
                        "headline": "The river allocation dispute, explained",
                        "dek": "Two reports point to a contested council decision.",
                        "editorial_angle": "Separate the council's stated action from unresolved consequences.",
                        "body_markdown": "## What happened\\n\\n" + (
                            "The monitored reports describe a council plan and objections from residents. "
                            "The available feed material does not establish the plan's legal basis or full effects. "
                        ) * 4,
                        "source_article_ids": [item["id"] for item in snapshot["articles"]],
                        "research_evidence_ids": [],
                    },
                }, snapshot)

        process_one_job(db, DraftProvider(), job)
        db.refresh(job)
        assert job.status == "completed"
        assert job.result["generated_article"]["status"] == "draft"
        assert job.result["generated_article"]["editorial_review_required"] is True
        story = db.get(Story, job.result["generated_article"]["story_id"])
        assert story is not None
        assert story.status == "draft"
        assert story.author_name == "AI Editorial Engine"
        assert db.query(StorySource).filter_by(story_id=story.id).count() == 2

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


def test_research_task_attempts_record_unconfigured_targets_and_retrieval_outcomes(investigation_client, monkeypatch):
    from app import institutional_sources
    calls = []
    monkeypatch.setattr(institutional_sources, "refresh_institutional_sources", lambda db, conflict_id, profile_id, **kwargs: (
        calls.append(kwargs) or {
            "retrieved": 1, "failed": 0, "requested_institutions": kwargs["institution_names"],
            "unmatched_institutions": ["Unlisted Authority"],
            "results": [{"institution": "Statistics Sweden", "status": "retrieved", "evidence_id": 41,
                         "source_url": "https://www.scb.se/official", "content_chars": 900}],
        }
    ))
    conflict_id, profile_id = investigation_client.test_ids
    queued = investigation_client.post(f"/conflicts/{conflict_id}/investigations?profile_id={profile_id}").json()
    class TaskProvider:
        def analyze(self, snapshot):
            return validate_analysis({
                "summary": "Official records are needed.", "claims": [], "omissions": [],
                "perspectives": [], "uncertainties": [],
                "research_tasks": [{"question": "Which statute governs this approval?",
                    "institution_names": ["Statistics Sweden", "Unlisted Authority"],
                    "source_type": "legislation", "search_terms": ["river basin approval statute"],
                    "why_it_matters": "Establish the legal decision-maker."}],
                "newsworthiness": {"score": None, "rationale": "Awaiting primary evidence."},
            }, snapshot)
    with investigation_client.test_session() as db:
        job = db.get(InvestigationJob, queued["id"])
        process_one_job(db, TaskProvider(), job)
        db.refresh(job)
        rows = db.query(ResearchTaskAttempt).filter_by(job_id=job.id).order_by(ResearchTaskAttempt.id).all()
        assert [row.status for row in rows] == ["retrieved", "not_configured"]
        assert rows[0].evidence_id == 41
        assert rows[0].source_url == "https://www.scb.se/official"
        assert rows[0].source_type == "legislation"
        assert rows[1].institution_name == "Unlisted Authority"
        assert "not configured" in rows[1].details
        assert job.result["research_task_attempts"][1]["status"] == "not_configured"
    response = investigation_client.get(f"/conflicts/{conflict_id}/research/task-runs")
    assert response.status_code == 200
    assert len(response.json()) == 2



@pytest.mark.parametrize(
    ("action_status", "research_completeness"),
    [
        ("proposed", "partial"),
        ("announced", "partial"),
        ("initiated", "sufficient_for_initial_assessment"),
        ("completed", "sufficient_for_initial_assessment"),
        ("unknown", "insufficient"),
    ],
)
def test_m43_action_status_and_research_completeness_remain_independent(
    investigation_client, action_status, research_completeness
):
    snapshot = {
        "articles": [{"id": 7, "title": "Public statement", "url": "https://example.test/a", "publisher": "Example"}],
        "existing_evidence": [{"id": 12, "source_title": "Primary record", "source_url": "https://example.test/e", "publisher": "Official source"}],
        "edition": {"institution_sources": []},
        "existing_authority_map": {"actors": [], "relationships": []},
    }
    result = validate_analysis({
        "claims": [], "research_tasks": [],
        "editorial_relevance": {
            "action_status": action_status,
            "research_completeness": research_completeness,
            "confidence": 0.6,
        },
        "authority_investigation": {
            "actors": [], "relationships": [],
            "open_questions": ["Has a binding decision actually been made?"],
            "research_gaps": ["The signed decision record has not been retrieved."],
        },
    }, snapshot)
    assert result["editorial_relevance"]["action_status"] == action_status
    assert result["editorial_relevance"]["research_completeness"] == research_completeness
    assert result["authority_investigation"]["relationships"] == []
    assert result["authority_investigation"]["open_questions"] == ["Has a binding decision actually been made?"]
    assert result["authority_investigation"]["research_gaps"] == ["The signed decision record has not been retrieved."]


def test_m43_authority_relationship_types_do_not_collapse_into_control_or_ownership(investigation_client):
    snapshot = {
        "articles": [{"id": 7, "title": "Coverage", "url": "https://example.test/a", "publisher": "Example"}],
        "existing_evidence": [{"id": 12, "source_title": "Regulation", "source_url": "https://example.test/e", "publisher": "Regulator"}],
        "edition": {"institution_sources": []},
        "existing_authority_map": {"actors": [], "relationships": []},
    }
    actors = [
        {"name": "Minister", "actor_type": "person"},
        {"name": "Private Company", "actor_type": "company"},
        {"name": "Regulator", "actor_type": "regulator"},
        {"name": "Political Adviser", "actor_type": "person"},
        {"name": "Public Board", "actor_type": "public_institution"},
        {"name": "Candidate", "actor_type": "person"},
    ]
    relationships = [
        {"source_actor": "Minister", "target_actor": "Private Company", "relationship_type": "recommends", "status": "claimed", "description": "A recommendation was reportedly made.", "article_ids": [7, 999]},
        {"source_actor": "Regulator", "target_actor": "Private Company", "relationship_type": "regulates", "status": "established", "description": "The regulator administers the relevant rule.", "legal_basis": "Regulation section 4.", "evidence_ids": [12]},
        {"source_actor": "Political Adviser", "target_actor": "Private Company", "relationship_type": "influences", "status": "claimed", "description": "Informal influence is alleged."},
        {"source_actor": "Public Board", "target_actor": "Candidate", "relationship_type": "appoints", "status": "established", "description": "The board makes the statutory appointment."},
    ]
    result = validate_analysis({
        "claims": [], "research_tasks": [],
        "authority_investigation": {"actors": actors, "relationships": relationships},
    }, snapshot)
    rows = {(row["source_actor"], row["target_actor"]): row for row in result["authority_investigation"]["relationships"]}
    assert rows[("Minister", "Private Company")]["relationship_type"] == "recommends"
    assert rows[("Minister", "Private Company")]["status"] == "claimed"
    assert rows[("Minister", "Private Company")]["article_ids"] == [7]
    assert rows[("Regulator", "Private Company")]["relationship_type"] == "regulates"
    assert rows[("Regulator", "Private Company")]["status"] == "established"
    assert rows[("Regulator", "Private Company")]["evidence_ids"] == [12]
    assert rows[("Political Adviser", "Private Company")]["relationship_type"] == "influences"
    assert rows[("Political Adviser", "Private Company")]["status"] == "claimed"
    assert rows[("Public Board", "Candidate")]["relationship_type"] == "appoints"
    assert rows[("Public Board", "Candidate")]["status"] == "established"
    assert not any(row["relationship_type"] == "owns" for row in rows.values())


def test_m43_unknown_and_not_established_are_preserved_and_unlinked_actors_are_dropped(investigation_client):
    snapshot = {
        "articles": [{"id": 7, "title": "Report", "url": "https://example.test/a", "publisher": "Example"}],
        "existing_evidence": [],
        "edition": {"institution_sources": []},
        "existing_authority_map": {"actors": [], "relationships": []},
    }
    result = validate_analysis({
        "claims": [], "research_tasks": [],
        "authority_investigation": {
            "actors": [{"name": "Regulator"}, {"name": "Company"}],
            "relationships": [
                {"source_actor": "Regulator", "target_actor": "Company", "relationship_type": "regulates", "status": "not_established", "description": "The reviewed material does not establish a regulatory relationship."},
                {"source_actor": "Regulator", "target_actor": "Company", "relationship_type": "regulates", "status": "unknown", "description": "The applicable jurisdiction has not yet been researched."},
                {"source_actor": "Unlisted Actor", "target_actor": "Company", "relationship_type": "owns", "status": "established"},
            ],
        },
    }, snapshot)
    rows = result["authority_investigation"]["relationships"]
    assert [row["status"] for row in rows] == ["not_established", "unknown"]
    assert all(row["source_actor"] == "Regulator" for row in rows)


def test_m45_editorial_self_review_is_complete_scored_and_source_scoped(investigation_client):
    snapshot = {"articles": [{"id": 7, "title": "Original report", "url": "https://example.test/a", "publisher": "Example"}],
                "existing_evidence": [{"id": 12, "source_title": "Official statistics", "source_url": "https://example.test/data", "publisher": "Statistics Office"}],
                "edition": {"institution_sources": []}}
    names = ("factual_grounding", "source_traceability", "attribution", "context", "perspective_coverage",
             "authority_and_consequences", "uncertainty_handling", "proportionality_and_relevance", "readability")
    dimensions = {name: {"score": 4, "rationale": "A reasoned editorial assessment.", "article_ids": [7, 999],
                         "research_evidence_ids": [12, 999]} for name in names}
    result = validate_analysis({
        "claims": [], "research_tasks": [],
        "article_draft": {"headline": "A sourced account of the river decision", "body_markdown": "The council approved a plan. " * 8,
                          "source_article_ids": [7], "research_evidence_ids": [12]},
        "article_evaluation": {"dimensions": dimensions, "issues": [{
            "severity": "major", "category": "missing_context", "description": "The draft needs the original impact assessment.",
            "article_ids": [7, 999], "research_evidence_ids": [12, 999],
        }], "improvement_priorities": ["Retrieve the underlying impact assessment."]},
    }, snapshot)
    review = result["article_evaluation"]
    assert review["status"] == "complete"
    assert review["review_signal"] == "human_review_required"
    assert review["overall_score"] == 4.0
    assert review["dimensions"]["factual_grounding"]["article_ids"] == [7]
    assert review["dimensions"]["factual_grounding"]["research_evidence_ids"] == [12]
    assert review["issues"][0]["article_ids"] == [7]
    assert review["issues"][0]["research_evidence_ids"] == [12]
    assert "not independent verification" in review["caveat"]


def test_m45_low_scores_and_critical_issues_raise_attention_without_approval(investigation_client):
    snapshot = {"articles": [{"id": 7, "title": "Report", "url": "https://example.test/a", "publisher": "Example"}],
                "existing_evidence": [], "edition": {"institution_sources": []}}
    names = ("factual_grounding", "source_traceability", "attribution", "context", "perspective_coverage",
             "authority_and_consequences", "uncertainty_handling", "proportionality_and_relevance", "readability")
    result = validate_analysis({
        "claims": [], "research_tasks": [],
        "article_draft": {"headline": "A report with serious unresolved questions", "body_markdown": "The available report does not establish consequences. " * 5,
                          "source_article_ids": [7]},
        "article_evaluation": {"dimensions": {
            name: {"score": 2 if name == "factual_grounding" else 4, "rationale": "A specific editorial reason."} for name in names
        }, "issues": [{"severity": "critical", "category": "unsupported_claim", "description": "A central claim lacks support."}]},
    }, snapshot)
    review = result["article_evaluation"]
    assert review["status"] == "complete"
    assert review["review_signal"] == "needs_attention"
    assert review["overall_score"] is not None
    assert review["issues"][0]["severity"] == "critical"
    assert "editorial approval" in review["caveat"]


def test_m45_incomplete_or_unprovided_evaluation_never_receives_a_score(investigation_client):
    snapshot = {"articles": [{"id": 7, "title": "Report", "url": "https://example.test/a", "publisher": "Example"}],
                "existing_evidence": [], "edition": {"institution_sources": []}}
    draft = {"headline": "A short sourced article title", "body_markdown": "Draft text. " * 15, "source_article_ids": [7]}
    missing = validate_analysis({"claims": [], "research_tasks": [], "article_draft": draft}, snapshot)
    assert missing["article_evaluation"]["status"] == "not_provided"
    assert missing["article_evaluation"]["overall_score"] is None
    names = ("factual_grounding", "source_traceability", "attribution", "context", "perspective_coverage",
             "authority_and_consequences", "uncertainty_handling", "proportionality_and_relevance", "readability")
    malformed = validate_analysis({
        "claims": [], "research_tasks": [], "article_draft": draft,
        "article_evaluation": {"dimensions": {
            name: {"score": True if name == "factual_grounding" else 4, "rationale": "A reason."} for name in names
        }},
    }, snapshot)
    assert malformed["article_evaluation"]["status"] == "incomplete"
    assert malformed["article_evaluation"]["overall_score"] is None
    assert malformed["article_evaluation"]["dimensions"]["factual_grounding"]["score"] is None



def _complete_evaluation(score=3):
    dimensions = ("factual_grounding", "source_traceability", "attribution", "context",
                  "perspective_coverage", "authority_and_consequences", "uncertainty_handling",
                  "proportionality_and_relevance", "readability")
    return {"dimensions": {name: {"score": score, "rationale": f"Assessment for {name}.", "article_ids": [7], "research_evidence_ids": []} for name in dimensions},
            "issues": [], "improvement_priorities": ["Clarify the decision's practical consequences."]}


def test_editorial_improvement_appends_revision_and_compares_evaluations(investigation_client, monkeypatch):
    from app.models import Story, StoryRevision
    conflict_id, profile_id = investigation_client.test_ids
    queued = investigation_client.post(f"/conflicts/{conflict_id}/investigations?profile_id={profile_id}").json()
    class InitialProvider:
        def analyze(self, snapshot):
            return validate_analysis({
                "summary": "Initial investigation.", "claims": [], "research_tasks": [],
                "newsworthiness": {"score": 60, "rationale": "Public consequences."},
                "article_draft": {"headline": "Initial river assessment", "dek": "First assessment.", "editorial_angle": "Explain the decision.",
                                  "body_markdown": "Initial sourced article text. " * 15, "source_article_ids": [snapshot["articles"][0]["id"]], "research_evidence_ids": []},
                "article_evaluation": _complete_evaluation(2),
            }, snapshot)
    with investigation_client.test_session() as db:
        job = db.get(InvestigationJob, queued["id"])
        process_one_job(db, InitialProvider(), job)
        db.refresh(job)
        story_id = job.result["generated_article"]["story_id"]
        original_snapshot = db.query(StoryRevision).filter_by(story_id=story_id).one().snapshot["content"].copy()
    class ImprovementProvider:
        def improve(self, snapshot, previous_draft, previous_evaluation, focus=None, prior_pass=None):
            assert previous_draft["headline"] == "Initial river assessment"
            assert previous_evaluation["overall_score"] == 2
            assert focus == "Explain consequences more clearly"
            result = validate_analysis({
                "summary": "Improved investigation.", "claims": [], "research_tasks": [],
                "newsworthiness": {"score": 60, "rationale": "No score change."},
                "article_draft": {"headline": "What the river plan changes for residents", "dek": "A clearer account.",
                                  "editorial_angle": "Explain practical consequences and remaining gaps.",
                                  "body_markdown": "Improved sourced article with clearer consequences. " * 15,
                                  "source_article_ids": [snapshot["articles"][0]["id"]], "research_evidence_ids": []},
                "article_evaluation": _complete_evaluation(4),
            }, snapshot)
            # Mirror OpenAICompatibleProvider.improve(), which validates the
            # investigation payload and then separately sanitizes this metadata.
            result["editorial_improvement"] = {
                "changed_sections": ["Consequences", "What remains unknown"],
                "revision_summary": "Clarified the practical effect and uncertainty.",
                "unresolved_priorities": [],
            }
            return result
    monkeypatch.setattr("app.investigation.OpenAICompatibleProvider", lambda: ImprovementProvider())
    response = investigation_client.post(f"/investigations/{queued['id']}/improve", json={"focus": "Explain consequences more clearly"})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["status"] == "improved" and data["comparison"]["score_delta"] == 2
    assert data["editorial_improvement"]["changed_sections"] == ["Consequences", "What remains unknown"]
    assert data["editorial_review_required"] is True
    with investigation_client.test_session() as db:
        story = db.get(Story, story_id)
        revisions = db.query(StoryRevision).filter_by(story_id=story_id).order_by(StoryRevision.revision_number).all()
        assert story.headline == "What the river plan changes for residents"
        assert len(revisions) == 2 and revisions[0].snapshot["content"] == original_snapshot
        assert revisions[1].snapshot["editorial_improvement"]["evaluation_comparison"]["score_delta"] == 2
        assert "human review required" in revisions[1].change_note


def test_editorial_improvement_refuses_human_edited_drafts(investigation_client, monkeypatch):
    from app.models import Story, StoryRevision
    from app.stories import _record_revision
    conflict_id, profile_id = investigation_client.test_ids
    queued = investigation_client.post(f"/conflicts/{conflict_id}/investigations?profile_id={profile_id}").json()
    class InitialProvider:
        def analyze(self, snapshot):
            return validate_analysis({"summary": "Initial investigation.", "claims": [], "research_tasks": [],
                "newsworthiness": {"score": 50, "rationale": "Initial."},
                "article_draft": {"headline": "Initial river assessment", "dek": "First assessment.", "editorial_angle": "Explain the decision.",
                                  "body_markdown": "Initial sourced article text. " * 15, "source_article_ids": [snapshot["articles"][0]["id"]], "research_evidence_ids": []}}, snapshot)
    with investigation_client.test_session() as db:
        job = db.get(InvestigationJob, queued["id"])
        process_one_job(db, InitialProvider(), job)
        story = db.query(Story).one()
        story.headline = "Editor changed this headline"
        _record_revision(db, story, "Editor", "Human editorial changes")
        db.commit()
        story_id = story.id
    class MustNotRunProvider:
        def improve(self, *args, **kwargs):
            raise AssertionError("Provider must not run when human edits exist")
    monkeypatch.setattr("app.investigation.OpenAICompatibleProvider", lambda: MustNotRunProvider())
    response = investigation_client.post(f"/investigations/{queued['id']}/improve", json={})
    assert response.status_code == 409 and "Human editorial changes" in response.json()["detail"]
    with investigation_client.test_session() as db:
        story = db.get(Story, story_id)
        assert story.headline == "Editor changed this headline"
        assert db.query(StoryRevision).filter_by(story_id=story_id).count() == 2
