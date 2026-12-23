from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import (AgencyConsequenceAssessment, AuthorityRelationship, Conflict, ConflictArticle, ConflictParty, ConflictResearchProfile, InstitutionalActor, NewsworthinessAssessment, ResearchEvidence)

router = APIRouter(prefix="/conflicts", tags=["conflict research"])



ACTOR_TYPES = {"person", "company", "government_body", "regulator", "court", "public_institution", "political_party", "ngo", "organisation", "other"}
AUTHORITY_RELATIONSHIP_TYPES = {
    "regulates", "owns", "appoints", "nominates", "recommends", "funds",
    "contracts_with", "licenses", "enforces", "legislates_for", "delegates_to",
    "vetoes", "influences", "accountable_to", "no_demonstrated_authority", "other",
}
AUTHORITY_RELATIONSHIP_STATUSES = {"established", "claimed", "disputed", "not_established", "unknown"}


class InstitutionalActorCreate(BaseModel):
    name: str = Field(min_length=2, max_length=250)
    actor_type: str = Field(default="organisation", max_length=40)
    role: str | None = Field(default=None, max_length=5000)
    description: str | None = Field(default=None, max_length=12000)
    jurisdiction: str | None = Field(default=None, max_length=250)


class InstitutionalActorUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=250)
    actor_type: str | None = Field(default=None, max_length=40)
    role: str | None = Field(default=None, max_length=5000)
    description: str | None = Field(default=None, max_length=12000)
    jurisdiction: str | None = Field(default=None, max_length=250)


class AuthorityRelationshipCreate(BaseModel):
    source_actor_id: int
    target_actor_id: int
    relationship_type: str = Field(max_length=50)
    status: str = "unknown"
    description: str = Field(min_length=5, max_length=12000)
    legal_basis: str | None = Field(default=None, max_length=12000)
    jurisdiction: str | None = Field(default=None, max_length=250)
    scope: str | None = Field(default=None, max_length=12000)
    limitations: str | None = Field(default=None, max_length=12000)
    confidence: float | None = Field(default=None, ge=0, le=1)
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    source_article_id: int | None = None
    research_evidence_id: int | None = None


class AuthorityRelationshipUpdate(BaseModel):
    source_actor_id: int | None = None
    target_actor_id: int | None = None
    relationship_type: str | None = Field(default=None, max_length=50)
    status: str | None = None
    description: str | None = Field(default=None, min_length=5, max_length=12000)
    legal_basis: str | None = Field(default=None, max_length=12000)
    jurisdiction: str | None = Field(default=None, max_length=250)
    scope: str | None = Field(default=None, max_length=12000)
    limitations: str | None = Field(default=None, max_length=12000)
    confidence: float | None = Field(default=None, ge=0, le=1)
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    source_article_id: int | None = None
    research_evidence_id: int | None = None


def _actor_out(item: InstitutionalActor) -> dict:
    return {key: getattr(item, key) for key in (
        "id", "conflict_id", "name", "actor_type", "role", "description",
        "jurisdiction", "created_at", "updated_at"
    )}


def _authority_relationship_out(item: AuthorityRelationship) -> dict:
    return {key: getattr(item, key) for key in (
        "id", "conflict_id", "source_actor_id", "target_actor_id", "relationship_type",
        "status", "description", "legal_basis", "jurisdiction", "scope", "limitations",
        "confidence", "valid_from", "valid_to", "source_article_id",
        "research_evidence_id", "created_at", "updated_at"
    )}


def _validate_authority_relationship(
    db: Session, conflict_id: int, values: dict, current: AuthorityRelationship | None = None
) -> dict:
    merged = {
        key: getattr(current, key) if current is not None else None
        for key in ("source_actor_id", "target_actor_id", "relationship_type", "status",
                    "source_article_id", "research_evidence_id")
    }
    merged.update({key: value for key, value in values.items() if key in merged})
    if merged["source_actor_id"] is None or merged["target_actor_id"] is None:
        raise HTTPException(422, "Both source_actor_id and target_actor_id are required")
    if merged["source_actor_id"] == merged["target_actor_id"]:
        raise HTTPException(422, "An actor cannot have an authority relationship with itself")
    for actor_id in (merged["source_actor_id"], merged["target_actor_id"]):
        actor = db.scalar(select(InstitutionalActor).where(
            InstitutionalActor.id == actor_id, InstitutionalActor.conflict_id == conflict_id
        ))
        if actor is None:
            raise HTTPException(422, "Both actors must belong to this conflict")
    if merged["relationship_type"] not in AUTHORITY_RELATIONSHIP_TYPES:
        raise HTTPException(422, "Unknown authority relationship type")
    if merged["status"] not in AUTHORITY_RELATIONSHIP_STATUSES:
        raise HTTPException(422, "Unknown authority relationship status")
    if merged["source_article_id"] is not None and merged["research_evidence_id"] is not None:
        raise HTTPException(422, "Link either a source article or research evidence, not both")
    if merged["source_article_id"] is not None:
        article_link = db.scalar(select(ConflictArticle).where(
            ConflictArticle.conflict_id == conflict_id,
            ConflictArticle.article_id == merged["source_article_id"],
        ))
        if article_link is None:
            raise HTTPException(422, "Source article must be linked to this conflict")
    if merged["research_evidence_id"] is not None:
        evidence = db.scalar(select(ResearchEvidence).where(
            ResearchEvidence.id == merged["research_evidence_id"],
            ResearchEvidence.conflict_id == conflict_id,
        ))
        if evidence is None:
            raise HTTPException(422, "Research evidence must belong to this conflict")
    return merged


class ProfileUpdate(BaseModel):
    overview: str | None = Field(default=None, max_length=12000)
    history: str | None = Field(default=None, max_length=12000)
    geographic_context: str | None = Field(default=None, max_length=12000)
    social_context: str | None = Field(default=None, max_length=12000)
    affected_population: str | None = Field(default=None, max_length=12000)
    open_questions: str | None = Field(default=None, max_length=12000)
    research_status: str = "in_progress"


class PartyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=250)
    party_type: str = Field(default="organisation", max_length=40)
    role: str | None = Field(default=None, max_length=5000)
    position: str | None = Field(default=None, max_length=5000)
    interests: str | None = Field(default=None, max_length=5000)
    resources_and_constraints: str | None = Field(default=None, max_length=5000)


class PartyUpdate(PartyCreate):
    name: str | None = Field(default=None, min_length=2, max_length=250)


class EvidenceCreate(BaseModel):
    category: str = Field(default="background", max_length=40)
    claim: str = Field(min_length=5, max_length=12000)
    source_title: str = Field(min_length=2, max_length=500)
    source_url: str = Field(min_length=8, max_length=2048)
    publisher: str | None = Field(default=None, max_length=250)
    published_at: datetime | None = None
    reliability: int = Field(default=3, ge=1, le=5)
    limitations: str | None = Field(default=None, max_length=5000)


class AssessmentCreate(BaseModel):
    impact: int = Field(ge=1, le=5)
    scale: int = Field(ge=1, le=5)
    severity: int = Field(ge=1, le=5)
    duration: int = Field(ge=1, le=5)
    proximity: int = Field(ge=1, le=5)
    public_interest: int = Field(ge=1, le=5)
    evidence_quality: int = Field(ge=1, le=5)
    rationale: str = Field(min_length=10, max_length=12000)


class AssessmentReassessmentCreate(AssessmentCreate):
    methodology_version: str = Field(default="m44-v1", min_length=3, max_length=40)
    reassessment_reason: str = Field(min_length=10, max_length=5000)


NEWSWORTHINESS_METHODOLOGY_VERSION = "m40-v1"


def calculate_newsworthiness_score(payload: AssessmentCreate) -> float:
    """Map the weighted 1–5 editorial rubric to 0–100; confidence stays separate."""
    weighted = (
        payload.impact * 0.25 + payload.scale * 0.20 + payload.severity * 0.15
        + payload.duration * 0.10 + payload.proximity * 0.10 + payload.public_interest * 0.20
    )
    return round((weighted - 1) * 25, 1)


_ASSESSMENT_WEIGHTS = {
    "impact": 0.25, "scale": 0.20, "severity": 0.15,
    "duration": 0.10, "proximity": 0.10, "public_interest": 0.20,
}

METHODOLOGY_VERSIONS = {
    "m40-v1": "Original weighted newsworthiness rubric; evidence quality is confidence only.",
    "m44-v1": "Versioned reassessment workflow using the same published weighted rubric; historical snapshots remain immutable.",
}


def methodology_snapshot(version: str) -> dict:
    if version not in METHODOLOGY_VERSIONS:
        raise HTTPException(422, "Unknown newsworthiness methodology version")
    return {
        "version": version,
        "description": METHODOLOGY_VERSIONS[version],
        "weights": dict(_ASSESSMENT_WEIGHTS),
        "dimension_scale": {"minimum": 1, "maximum": 5},
        "score_scale": {"minimum": 0, "maximum": 100},
        "evidence_quality_role": "confidence_only_not_part_of_score",
    }


def build_assessment_history(items: list[NewsworthinessAssessment]) -> list[dict]:
    """Explain immutable score snapshots and compare only like-for-like methodologies."""
    ordered = sorted(items, key=lambda item: (item.assessed_at, item.id))
    by_id = {item.id: item for item in ordered}
    output = []
    previous = None
    for item in ordered:
        row = _assessment_out(item)
        snapshot = getattr(item, "methodology_snapshot", None) or methodology_snapshot(
            getattr(item, "methodology_version", NEWSWORTHINESS_METHODOLOGY_VERSION)
        )
        weights = snapshot.get("weights", _ASSESSMENT_WEIGHTS)
        row["score_components"] = {
            key: {"value": getattr(item, key), "weight": weight,
                  "contribution": round((getattr(item, key) - 1) * 25 * weight, 2)}
            for key, weight in weights.items()
        }
        row["methodology_snapshot"] = snapshot
        parent_id = getattr(item, "reassessment_of_id", None)
        parent = by_id.get(parent_id)
        if parent is not None:
            parent_snapshot = getattr(parent, "methodology_snapshot", None) or methodology_snapshot(
                getattr(parent, "methodology_version", NEWSWORTHINESS_METHODOLOGY_VERSION)
            )
            comparable = (getattr(item, "methodology_version", None) == getattr(parent, "methodology_version", None)
                          and snapshot == parent_snapshot)
            row["comparison_to_parent"] = {
                "assessment_id": parent.id, "methodology_comparable": comparable,
                "score_delta": round(item.score - parent.score, 1) if comparable else None,
            }
        else:
            row["comparison_to_parent"] = None
        if previous is None:
            row["change_from_previous"] = None
        else:
            previous_snapshot = getattr(previous, "methodology_snapshot", None) or methodology_snapshot(
                getattr(previous, "methodology_version", NEWSWORTHINESS_METHODOLOGY_VERSION)
            )
            comparable = (getattr(item, "methodology_version", None) == getattr(previous, "methodology_version", None)
                          and snapshot == previous_snapshot)
            row["change_from_previous"] = {
                "methodology_comparable": comparable,
                "score_delta": round(item.score - previous.score, 1) if comparable else None,
                "confidence_delta": item.evidence_quality - previous.evidence_quality,
                "component_deltas": ({key: getattr(item, key) - getattr(previous, key) for key in weights}
                                     if comparable else None),
            }
        output.append(row)
        previous = item
    return list(reversed(output))


def _require_conflict(db: Session, conflict_id: int) -> Conflict:
    conflict = db.get(Conflict, conflict_id)
    if conflict is None:
        raise HTTPException(404, "Conflict not found")
    return conflict


def _profile_out(profile: ConflictResearchProfile | None, conflict_id: int) -> dict:
    if profile is None:
        return {
            "conflict_id": conflict_id, "overview": None, "history": None,
            "geographic_context": None, "social_context": None, "affected_population": None,
            "open_questions": None, "research_status": "not_started", "updated_at": None,
        }
    return {key: getattr(profile, key) for key in (
        "conflict_id", "overview", "history", "geographic_context", "social_context",
        "affected_population", "open_questions", "research_status", "updated_at"
    )}


def _party_out(item: ConflictParty) -> dict:
    return {key: getattr(item, key) for key in (
        "id", "conflict_id", "name", "party_type", "role", "position",
        "interests", "resources_and_constraints", "created_at"
    )}


def _evidence_out(item: ResearchEvidence) -> dict:
    return {key: getattr(item, key) for key in (
        "id", "conflict_id", "category", "claim", "source_title", "source_url",
        "publisher", "published_at", "reliability", "limitations", "source_content", "retrieved_at", "content_hash", "content_type", "http_status", "added_at"
    )}


def _assessment_out(item: NewsworthinessAssessment) -> dict:
    return {key: getattr(item, key, None) for key in (
        "id", "conflict_id", "impact", "scale", "severity", "duration",
        "proximity", "public_interest", "evidence_quality", "score", "rationale",
        "methodology_version", "agency_assessment_ids", "methodology_snapshot",
        "reassessment_of_id", "reassessment_reason", "assessed_at"
    )}


@router.get("/{conflict_id}/research")
def get_research(conflict_id: int, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    profile = db.scalar(select(ConflictResearchProfile).where(ConflictResearchProfile.conflict_id == conflict_id))
    parties = db.scalars(select(ConflictParty).where(ConflictParty.conflict_id == conflict_id).order_by(ConflictParty.id)).all()
    evidence = db.scalars(select(ResearchEvidence).where(ResearchEvidence.conflict_id == conflict_id).order_by(ResearchEvidence.added_at.desc())).all()
    assessments = db.scalars(select(NewsworthinessAssessment).where(NewsworthinessAssessment.conflict_id == conflict_id).order_by(NewsworthinessAssessment.assessed_at.desc())).all()
    return {
        "profile": _profile_out(profile, conflict_id),
        "parties": [_party_out(item) for item in parties],
        "evidence": [_evidence_out(item) for item in evidence],
        "assessments": build_assessment_history(assessments),
    }


@router.put("/{conflict_id}/research")
def update_research(conflict_id: int, payload: ProfileUpdate, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    if payload.research_status not in {"not_started", "in_progress", "ready"}:
        raise HTTPException(422, "research_status must be not_started, in_progress or ready")
    profile = db.scalar(select(ConflictResearchProfile).where(ConflictResearchProfile.conflict_id == conflict_id))
    if profile is None:
        profile = ConflictResearchProfile(conflict_id=conflict_id)
        db.add(profile)
    for key, value in payload.model_dump().items():
        setattr(profile, key, value)
    profile.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(profile)
    return _profile_out(profile, conflict_id)


@router.post("/{conflict_id}/parties", status_code=status.HTTP_201_CREATED)
def add_party(conflict_id: int, payload: PartyCreate, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    item = ConflictParty(conflict_id=conflict_id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return _party_out(item)


@router.patch("/{conflict_id}/parties/{party_id}")
def update_party(conflict_id: int, party_id: int, payload: PartyUpdate, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    item = db.scalar(select(ConflictParty).where(ConflictParty.id == party_id, ConflictParty.conflict_id == conflict_id))
    if item is None:
        raise HTTPException(404, "Party not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return _party_out(item)


@router.delete("/{conflict_id}/parties/{party_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_party(conflict_id: int, party_id: int, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    item = db.scalar(select(ConflictParty).where(ConflictParty.id == party_id, ConflictParty.conflict_id == conflict_id))
    if item is None:
        raise HTTPException(404, "Party not found")
    db.delete(item)
    db.commit()


@router.post("/{conflict_id}/evidence", status_code=status.HTTP_201_CREATED)
def add_evidence(conflict_id: int, payload: EvidenceCreate, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    item = ResearchEvidence(conflict_id=conflict_id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return _evidence_out(item)


@router.delete("/{conflict_id}/evidence/{evidence_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_evidence(conflict_id: int, evidence_id: int, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    item = db.scalar(select(ResearchEvidence).where(ResearchEvidence.id == evidence_id, ResearchEvidence.conflict_id == conflict_id))
    if item is None:
        raise HTTPException(404, "Evidence record not found")
    db.delete(item)
    db.commit()


@router.post("/{conflict_id}/assessments", status_code=status.HTTP_201_CREATED)
def add_assessment(conflict_id: int, payload: AssessmentCreate, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    # Agency findings inform the rationale, but do not alter rubric weights.
    agency_rows = db.scalars(select(AgencyConsequenceAssessment).where(
        AgencyConsequenceAssessment.conflict_id == conflict_id
    ).order_by(AgencyConsequenceAssessment.recorded_at, AgencyConsequenceAssessment.id)).all()
    score = calculate_newsworthiness_score(payload)
    rationale = payload.rationale
    if agency_rows:
        lines = ["\n\nAgency and consequence evidence considered (M40):"]
        for row in agency_rows:
            consequence = row.practical_consequences or row.what_changed or "No practical consequence established."
            lines.append(
                f"- Assessment #{row.id}: {row.event_status}; {row.epistemic_status}; "
                f"action: {row.action}; consequence: {consequence}; "
                f"uncertainty: {row.uncertainty or 'Not specified.'}"
            )
        rationale += "\n".join(lines)
    item = NewsworthinessAssessment(
        conflict_id=conflict_id, score=score, rationale=rationale,
        methodology_version=NEWSWORTHINESS_METHODOLOGY_VERSION,
        methodology_snapshot=methodology_snapshot(NEWSWORTHINESS_METHODOLOGY_VERSION),
        agency_assessment_ids=[row.id for row in agency_rows],
        **payload.model_dump(exclude={"rationale"}),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _assessment_out(item)


@router.post("/{conflict_id}/assessments/{assessment_id}/reassess", status_code=status.HTTP_201_CREATED)
def reassess_newsworthiness(conflict_id: int, assessment_id: int, payload: AssessmentReassessmentCreate, db: Session = Depends(get_db)):
    """Append a new immutable assessment linked to an earlier snapshot."""
    _require_conflict(db, conflict_id)
    previous = db.scalar(select(NewsworthinessAssessment).where(
        NewsworthinessAssessment.id == assessment_id,
        NewsworthinessAssessment.conflict_id == conflict_id,
    ))
    if previous is None:
        raise HTTPException(404, "Historical assessment not found for this conflict")
    snapshot = methodology_snapshot(payload.methodology_version)
    agency_rows = db.scalars(select(AgencyConsequenceAssessment).where(
        AgencyConsequenceAssessment.conflict_id == conflict_id
    ).order_by(AgencyConsequenceAssessment.recorded_at, AgencyConsequenceAssessment.id)).all()
    item = NewsworthinessAssessment(
        conflict_id=conflict_id, score=calculate_newsworthiness_score(payload),
        rationale=payload.rationale, methodology_version=payload.methodology_version,
        methodology_snapshot=snapshot, agency_assessment_ids=[row.id for row in agency_rows],
        reassessment_of_id=previous.id, reassessment_reason=payload.reassessment_reason,
        **payload.model_dump(exclude={"rationale", "methodology_version", "reassessment_reason"}),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _assessment_out(item)



AGENCY_EVENT_STATUSES = {"completed", "announced", "proposed", "attempted", "disputed", "unknown"}
AGENCY_EPISTEMIC_STATUSES = {"established", "claimed", "disputed", "not_established", "unknown"}


class AgencyConsequenceCreate(BaseModel):
    event_status: str = "unknown"
    action: str = Field(min_length=5, max_length=12000)
    actor_id: int | None = None
    decision_basis: str | None = Field(default=None, max_length=12000)
    authority_relationship_id: int | None = None
    what_changed: str | None = Field(default=None, max_length=12000)
    practical_consequences: str | None = Field(default=None, max_length=12000)
    affected_parties: list[str] = Field(default_factory=list, max_length=50)
    uncertainty: str | None = Field(default=None, max_length=12000)
    epistemic_status: str = "unknown"
    confidence: float | None = Field(default=None, ge=0, le=1)
    source_article_id: int | None = None
    research_evidence_id: int | None = None


def _agency_assessment_out(item: AgencyConsequenceAssessment) -> dict:
    return {key: getattr(item, key) for key in (
        "id", "conflict_id", "event_status", "action", "actor_id", "decision_basis",
        "authority_relationship_id", "what_changed", "practical_consequences",
        "affected_parties", "uncertainty", "epistemic_status", "confidence",
        "source_article_id", "research_evidence_id", "recorded_at"
    )}


@router.get("/{conflict_id}/agency-assessments")
def list_agency_assessments(conflict_id: int, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    rows = db.scalars(select(AgencyConsequenceAssessment).where(
        AgencyConsequenceAssessment.conflict_id == conflict_id
    ).order_by(AgencyConsequenceAssessment.recorded_at.desc(), AgencyConsequenceAssessment.id.desc())).all()
    return [_agency_assessment_out(item) for item in rows]


@router.post("/{conflict_id}/agency-assessments", status_code=status.HTTP_201_CREATED)
def add_agency_assessment(conflict_id: int, payload: AgencyConsequenceCreate, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    values = payload.model_dump()
    if values["event_status"] not in AGENCY_EVENT_STATUSES:
        raise HTTPException(422, "Unknown event_status")
    if values["epistemic_status"] not in AGENCY_EPISTEMIC_STATUSES:
        raise HTTPException(422, "Unknown epistemic_status")
    if values["source_article_id"] is not None and values["research_evidence_id"] is not None:
        raise HTTPException(422, "Link either a source article or research evidence, not both")
    if values["actor_id"] is not None and db.scalar(select(InstitutionalActor).where(
        InstitutionalActor.id == values["actor_id"], InstitutionalActor.conflict_id == conflict_id
    )) is None:
        raise HTTPException(422, "Actor must belong to this conflict")
    if values["authority_relationship_id"] is not None and db.scalar(select(AuthorityRelationship).where(
        AuthorityRelationship.id == values["authority_relationship_id"],
        AuthorityRelationship.conflict_id == conflict_id,
    )) is None:
        raise HTTPException(422, "Authority relationship must belong to this conflict")
    if values["source_article_id"] is not None and db.scalar(select(ConflictArticle).where(
        ConflictArticle.conflict_id == conflict_id, ConflictArticle.article_id == values["source_article_id"]
    )) is None:
        raise HTTPException(422, "Source article must be linked to this conflict")
    if values["research_evidence_id"] is not None and db.scalar(select(ResearchEvidence).where(
        ResearchEvidence.conflict_id == conflict_id, ResearchEvidence.id == values["research_evidence_id"]
    )) is None:
        raise HTTPException(422, "Research evidence must belong to this conflict")
    item = AgencyConsequenceAssessment(conflict_id=conflict_id, **values)
    db.add(item)
    db.commit()
    db.refresh(item)
    return _agency_assessment_out(item)


@router.get("/{conflict_id}/authority")
def get_authority_map(conflict_id: int, db: Session = Depends(get_db)):
    """Return the conflict's actors and explicitly qualified authority relationships."""
    _require_conflict(db, conflict_id)
    actors = db.scalars(
        select(InstitutionalActor).where(InstitutionalActor.conflict_id == conflict_id)
        .order_by(InstitutionalActor.name, InstitutionalActor.id)
    ).all()
    relationships = db.scalars(
        select(AuthorityRelationship).where(AuthorityRelationship.conflict_id == conflict_id)
        .order_by(AuthorityRelationship.id)
    ).all()
    return {
        "conflict_id": conflict_id,
        "actors": [_actor_out(item) for item in actors],
        "relationships": [_authority_relationship_out(item) for item in relationships],
        "relationship_statuses": sorted(AUTHORITY_RELATIONSHIP_STATUSES),
    }


@router.post("/{conflict_id}/actors", status_code=status.HTTP_201_CREATED)
def add_institutional_actor(conflict_id: int, payload: InstitutionalActorCreate, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    if payload.actor_type not in ACTOR_TYPES:
        raise HTTPException(422, "Unknown institutional actor type")
    item = InstitutionalActor(conflict_id=conflict_id, **payload.model_dump())
    db.add(item)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(409, "An actor with this name already exists in this conflict")
    db.refresh(item)
    return _actor_out(item)


@router.patch("/{conflict_id}/actors/{actor_id}")
def update_institutional_actor(conflict_id: int, actor_id: int, payload: InstitutionalActorUpdate, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    item = db.scalar(select(InstitutionalActor).where(
        InstitutionalActor.id == actor_id, InstitutionalActor.conflict_id == conflict_id
    ))
    if item is None:
        raise HTTPException(404, "Institutional actor not found")
    updates = payload.model_dump(exclude_unset=True)
    if "actor_type" in updates and updates["actor_type"] not in ACTOR_TYPES:
        raise HTTPException(422, "Unknown institutional actor type")
    for key, value in updates.items():
        if value is not None:
            setattr(item, key, value)
    item.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(item)
    return _actor_out(item)


@router.delete("/{conflict_id}/actors/{actor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_institutional_actor(conflict_id: int, actor_id: int, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    item = db.scalar(select(InstitutionalActor).where(
        InstitutionalActor.id == actor_id, InstitutionalActor.conflict_id == conflict_id
    ))
    if item is None:
        raise HTTPException(404, "Institutional actor not found")
    db.delete(item)
    db.commit()


@router.post("/{conflict_id}/authority-relationships", status_code=status.HTTP_201_CREATED)
def add_authority_relationship(conflict_id: int, payload: AuthorityRelationshipCreate, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    values = payload.model_dump()
    _validate_authority_relationship(db, conflict_id, values)
    item = AuthorityRelationship(conflict_id=conflict_id, **values)
    db.add(item)
    db.commit()
    db.refresh(item)
    return _authority_relationship_out(item)


@router.patch("/{conflict_id}/authority-relationships/{relationship_id}")
def update_authority_relationship(conflict_id: int, relationship_id: int, payload: AuthorityRelationshipUpdate, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    item = db.scalar(select(AuthorityRelationship).where(
        AuthorityRelationship.id == relationship_id,
        AuthorityRelationship.conflict_id == conflict_id,
    ))
    if item is None:
        raise HTTPException(404, "Authority relationship not found")
    updates = payload.model_dump(exclude_unset=True)
    merged = _validate_authority_relationship(db, conflict_id, updates, current=item)
    for key, value in updates.items():
        setattr(item, key, value)
    item.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(item)
    return _authority_relationship_out(item)


@router.delete("/{conflict_id}/authority-relationships/{relationship_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_authority_relationship(conflict_id: int, relationship_id: int, db: Session = Depends(get_db)):
    _require_conflict(db, conflict_id)
    item = db.scalar(select(AuthorityRelationship).where(
        AuthorityRelationship.id == relationship_id,
        AuthorityRelationship.conflict_id == conflict_id,
    ))
    if item is None:
        raise HTTPException(404, "Authority relationship not found")
    db.delete(item)
    db.commit()
