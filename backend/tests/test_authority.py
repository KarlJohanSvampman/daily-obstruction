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
def authority_client():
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
        conflict = Conflict(title="Appointment and public authority")
        other_conflict = Conflict(title="Unrelated conflict")
        db.add_all([source, conflict, other_conflict])
        db.flush()
        article = SourceArticle(
            source_id=source.id, title="Official appointment process",
            canonical_url="https://example.test/appointment",
            published_at=datetime.now(timezone.utc),
        )
        other_article = SourceArticle(
            source_id=source.id, title="Unrelated report",
            canonical_url="https://example.test/other",
        )
        evidence = ResearchEvidence(
            conflict_id=conflict.id, category="legal",
            claim="The statute assigns appointment authority to the board.",
            source_title="Appointment statute", source_url="https://example.test/statute",
            publisher="Official Gazette",
        )
        db.add_all([article, other_article, evidence])
        db.flush()
        db.add(ConflictArticle(conflict_id=conflict.id, article_id=article.id))
        db.add(ConflictArticle(conflict_id=other_conflict.id, article_id=other_article.id))
        db.commit()
        ids = (conflict.id, other_conflict.id, article.id, evidence.id)
    try:
        with TestClient(app) as client:
            client.test_ids = ids
            yield client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_authority_api_records_directed_relationship_and_provenance(authority_client):
    conflict_id, _, article_id, _ = authority_client.test_ids
    first = authority_client.post(f"/conflicts/{conflict_id}/actors", json={
        "name": "Appointment Board", "actor_type": "public_institution",
        "role": "Makes appointments under the governing statute.",
    })
    second = authority_client.post(f"/conflicts/{conflict_id}/actors", json={
        "name": "Candidate", "actor_type": "person",
    })
    assert first.status_code == 201
    assert second.status_code == 201

    relationship = authority_client.post(f"/conflicts/{conflict_id}/authority-relationships", json={
        "source_actor_id": first.json()["id"],
        "target_actor_id": second.json()["id"],
        "relationship_type": "appoints",
        "status": "established",
        "description": "The board formally appoints the candidate.",
        "legal_basis": "Appointment statute, section 4.",
        "jurisdiction": "National",
        "scope": "Appointment to the specified public office.",
        "limitations": "Subject to statutory eligibility requirements.",
        "confidence": 0.95,
        "source_article_id": article_id,
    })
    assert relationship.status_code == 201
    assert relationship.json()["status"] == "established"
    assert relationship.json()["source_article_id"] == article_id

    authority = authority_client.get(f"/conflicts/{conflict_id}/authority")
    assert authority.status_code == 200
    assert len(authority.json()["actors"]) == 2
    assert authority.json()["relationships"][0]["relationship_type"] == "appoints"


def test_authority_api_keeps_unknown_and_not_established_distinct(authority_client):
    conflict_id, _, _, _ = authority_client.test_ids
    a = authority_client.post(f"/conflicts/{conflict_id}/actors", json={"name": "President", "actor_type": "person"}).json()
    b = authority_client.post(f"/conflicts/{conflict_id}/actors", json={"name": "Private Company", "actor_type": "company"}).json()
    response = authority_client.post(f"/conflicts/{conflict_id}/authority-relationships", json={
        "source_actor_id": a["id"], "target_actor_id": b["id"],
        "relationship_type": "no_demonstrated_authority",
        "status": "not_established",
        "description": "No formal authority relationship has been established in the reviewed sources.",
    })
    assert response.status_code == 201
    assert response.json()["status"] == "not_established"

    unknown = authority_client.post(f"/conflicts/{conflict_id}/authority-relationships", json={
        "source_actor_id": a["id"], "target_actor_id": b["id"],
        "relationship_type": "regulates", "status": "unknown",
        "description": "The applicable regulatory powers have not yet been researched.",
    })
    assert unknown.status_code == 201
    assert unknown.json()["status"] == "unknown"


def test_authority_api_rejects_cross_conflict_actors_and_unlinked_sources(authority_client):
    conflict_id, other_conflict_id, article_id, _ = authority_client.test_ids
    actor = authority_client.post(f"/conflicts/{conflict_id}/actors", json={"name": "Local Board"}).json()
    other_actor = authority_client.post(f"/conflicts/{conflict_id}/actors", json={"name": "Local Candidate"}).json()
    foreign_actor = authority_client.post(f"/conflicts/{other_conflict_id}/actors", json={"name": "Foreign Board"}).json()

    cross_conflict = authority_client.post(f"/conflicts/{conflict_id}/authority-relationships", json={
        "source_actor_id": actor["id"], "target_actor_id": foreign_actor["id"],
        "relationship_type": "appoints", "description": "A relationship across unrelated conflict records.",
    })
    assert cross_conflict.status_code == 422

    both_sources = authority_client.post(f"/conflicts/{conflict_id}/authority-relationships", json={
        "source_actor_id": actor["id"], "target_actor_id": other_actor["id"],
        "relationship_type": "influences", "description": "Two provenance references should be rejected.",
        "source_article_id": article_id, "research_evidence_id": authority_client.test_ids[3],
    })
    assert both_sources.status_code == 422

    missing_source = authority_client.post(f"/conflicts/{conflict_id}/authority-relationships", json={
        "source_actor_id": actor["id"], "target_actor_id": other_actor["id"],
        "relationship_type": "appoints", "description": "The source article is not linked.",
        "source_article_id": article_id + 100,
    })
    assert missing_source.status_code == 422


def test_authority_api_scopes_reads_and_deletes_to_conflict(authority_client):
    conflict_id, other_conflict_id, _, _ = authority_client.test_ids
    actor = authority_client.post(f"/conflicts/{conflict_id}/actors", json={"name": "Regulator"}).json()
    foreign_read = authority_client.get(f"/conflicts/{other_conflict_id}/authority")
    assert foreign_read.status_code == 200
    assert foreign_read.json()["actors"] == []

    deleted = authority_client.delete(f"/conflicts/{conflict_id}/actors/{actor['id']}")
    assert deleted.status_code == 204
    assert authority_client.patch(f"/conflicts/{conflict_id}/actors/{actor['id']}", json={"role": "Changed"}).status_code == 404



def test_agency_assessment_records_action_consequence_and_epistemic_status(authority_client):
    from app.models import AgencyConsequenceAssessment
    conflict_id, _, article_id, evidence_id = authority_client.test_ids
    actor = authority_client.post(f"/conflicts/{conflict_id}/actors", json={
        "name": "Transport Ministry", "actor_type": "government_body",
    }).json()
    response = authority_client.post(f"/conflicts/{conflict_id}/agency-assessments", json={
        "event_status": "completed",
        "action": "The ministry issued the binding route approval.",
        "actor_id": actor["id"],
        "decision_basis": "Statutory approval power under section 12.",
        "what_changed": "The route became legally approved.",
        "practical_consequences": "Construction may proceed subject to remaining permits.",
        "affected_parties": ["Residents", "Transport operator"],
        "epistemic_status": "established",
        "confidence": 0.9,
        "research_evidence_id": evidence_id,
    })
    assert response.status_code == 201
    assert response.json()["event_status"] == "completed"
    assert response.json()["what_changed"] == "The route became legally approved."
    assert response.json()["source_article_id"] is None
    history = authority_client.get(f"/conflicts/{conflict_id}/agency-assessments")
    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["actor_id"] == actor["id"]


def test_agency_assessment_rejects_cross_conflict_and_ambiguous_evidence(authority_client):
    conflict_id, other_conflict_id, article_id, evidence_id = authority_client.test_ids
    foreign = authority_client.post(f"/conflicts/{other_conflict_id}/actors", json={"name": "Foreign Agency"}).json()
    bad_actor = authority_client.post(f"/conflicts/{conflict_id}/agency-assessments", json={
        "action": "The agency made a decision.", "actor_id": foreign["id"],
    })
    assert bad_actor.status_code == 422
    both_sources = authority_client.post(f"/conflicts/{conflict_id}/agency-assessments", json={
        "action": "The agency made a decision.", "source_article_id": article_id,
        "research_evidence_id": evidence_id,
    })
    assert both_sources.status_code == 422
    unknown_status = authority_client.post(f"/conflicts/{conflict_id}/agency-assessments", json={
        "action": "The agency made a decision.", "event_status": "rumoured",
    })
    assert unknown_status.status_code == 422


def test_newsworthiness_assessment_snapshots_agency_evidence_without_changing_score(authority_client):
    conflict_id, _, _, evidence_id = authority_client.test_ids
    agency = authority_client.post(f"/conflicts/{conflict_id}/agency-assessments", json={
        "event_status": "announced",
        "action": "The minister announced an intended review.",
        "practical_consequences": "No immediate legal change has occurred.",
        "uncertainty": "The review has not yet been initiated.",
        "epistemic_status": "established",
        "research_evidence_id": evidence_id,
    })
    assert agency.status_code == 201
    assessment = authority_client.post(f"/conflicts/{conflict_id}/assessments", json={
        "impact": 3, "scale": 3, "severity": 3, "duration": 3,
        "proximity": 3, "public_interest": 3, "evidence_quality": 2,
        "rationale": "The underlying issue may affect public services.",
    })
    assert assessment.status_code == 201
    result = assessment.json()
    assert result["score"] == 50.0
    assert result["methodology_version"] == "m40-v1"
    assert result["agency_assessment_ids"] == [agency.json()["id"]]
    assert "announced" in result["rationale"]
    assert "No immediate legal change has occurred." in result["rationale"]



def test_m44_reassessment_appends_versioned_snapshot_without_mutating_history(authority_client):
    conflict_id, _, _, evidence_id = authority_client.test_ids
    original = authority_client.post(f"/conflicts/{conflict_id}/assessments", json={
        "impact": 2, "scale": 2, "severity": 2, "duration": 2,
        "proximity": 2, "public_interest": 2, "evidence_quality": 2,
        "rationale": "The original assessment reflects the initial evidence.",
    })
    assert original.status_code == 201
    original_snapshot = original.json().copy()
    agency = authority_client.post(f"/conflicts/{conflict_id}/agency-assessments", json={
        "event_status": "completed", "action": "The regulator issued a binding decision.",
        "epistemic_status": "established", "research_evidence_id": evidence_id,
    })
    assert agency.status_code == 201
    revised = authority_client.post(f"/conflicts/{conflict_id}/assessments/{original.json()['id']}/reassess", json={
        "impact": 4, "scale": 3, "severity": 3, "duration": 3,
        "proximity": 3, "public_interest": 4, "evidence_quality": 4,
        "rationale": "New primary evidence establishes a materially greater impact.",
        "methodology_version": "m44-v1",
        "reassessment_reason": "A binding regulatory decision has since been documented.",
    })
    assert revised.status_code == 201
    result = revised.json()
    assert result["id"] != original_snapshot["id"]
    assert result["reassessment_of_id"] == original_snapshot["id"]
    assert result["methodology_version"] == "m44-v1"
    assert result["methodology_snapshot"]["weights"]["impact"] == 0.25
    assert result["reassessment_reason"].startswith("A binding")
    assert result["agency_assessment_ids"] == [agency.json()["id"]]
    history = authority_client.get(f"/conflicts/{conflict_id}/research").json()["assessments"]
    new_row = next(row for row in history if row["id"] == result["id"])
    old_row = next(row for row in history if row["id"] == original_snapshot["id"])
    assert old_row["score"] == original_snapshot["score"]
    assert old_row["methodology_version"] == "m40-v1"
    assert new_row["comparison_to_parent"]["assessment_id"] == old_row["id"]
    assert new_row["comparison_to_parent"]["methodology_comparable"] is False
    assert new_row["comparison_to_parent"]["score_delta"] is None
    assert new_row["change_from_previous"]["methodology_comparable"] is False
    assert new_row["change_from_previous"]["score_delta"] is None


def test_m44_reassessment_rejects_parent_from_another_conflict(authority_client):
    conflict_id, other_conflict_id, _, _ = authority_client.test_ids
    original = authority_client.post(f"/conflicts/{conflict_id}/assessments", json={
        "impact": 3, "scale": 3, "severity": 3, "duration": 3,
        "proximity": 3, "public_interest": 3, "evidence_quality": 3,
        "rationale": "An assessment belongs to the first conflict.",
    })
    response = authority_client.post(f"/conflicts/{other_conflict_id}/assessments/{original.json()['id']}/reassess", json={
        "impact": 3, "scale": 3, "severity": 3, "duration": 3,
        "proximity": 3, "public_interest": 3, "evidence_quality": 3,
        "rationale": "This reassessment must not cross conflict boundaries.",
        "methodology_version": "m44-v1",
        "reassessment_reason": "Attempt to reuse an unrelated historical assessment.",
    })
    assert response.status_code == 404


def test_m44_reassessment_rejects_unknown_methodology_version(authority_client):
    conflict_id, _, _, _ = authority_client.test_ids
    original = authority_client.post(f"/conflicts/{conflict_id}/assessments", json={
        "impact": 3, "scale": 3, "severity": 3, "duration": 3,
        "proximity": 3, "public_interest": 3, "evidence_quality": 3,
        "rationale": "A historical assessment for version validation.",
    })
    response = authority_client.post(f"/conflicts/{conflict_id}/assessments/{original.json()['id']}/reassess", json={
        "impact": 3, "scale": 3, "severity": 3, "duration": 3,
        "proximity": 3, "public_interest": 3, "evidence_quality": 3,
        "rationale": "This must reject an unregistered methodology.",
        "methodology_version": "invented-v99",
        "reassessment_reason": "Testing methodology registry validation.",
    })
    assert response.status_code == 422
