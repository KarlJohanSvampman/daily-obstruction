from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Conflict, ConflictParty, ConflictResearchProfile, NewsworthinessAssessment, ResearchEvidence

router = APIRouter(prefix="/conflicts", tags=["conflict research"])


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


def build_assessment_history(items: list[NewsworthinessAssessment]) -> list[dict]:
    """Explain each immutable score and compare it with the prior snapshot."""
    ordered = sorted(items, key=lambda item: (item.assessed_at, item.id))
    output = []
    previous = None
    for item in ordered:
        row = _assessment_out(item)
        row["score_components"] = {
            key: {
                "value": getattr(item, key),
                "weight": weight,
                "contribution": round((getattr(item, key) - 1) * 25 * weight, 2),
            }
            for key, weight in _ASSESSMENT_WEIGHTS.items()
        }
        if previous is None:
            row["change_from_previous"] = None
        else:
            row["change_from_previous"] = {
                "score_delta": round(item.score - previous.score, 1),
                "confidence_delta": item.evidence_quality - previous.evidence_quality,
                "component_deltas": {
                    key: getattr(item, key) - getattr(previous, key)
                    for key in _ASSESSMENT_WEIGHTS
                },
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
    return {key: getattr(item, key) for key in (
        "id", "conflict_id", "impact", "scale", "severity", "duration",
        "proximity", "public_interest", "evidence_quality", "score", "rationale", "assessed_at"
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
    # Evidence quality is confidence, not newsworthiness.
    score = calculate_newsworthiness_score(payload)
    item = NewsworthinessAssessment(conflict_id=conflict_id, score=score, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return _assessment_out(item)
