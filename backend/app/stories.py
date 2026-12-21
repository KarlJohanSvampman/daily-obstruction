from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models import Conflict, ConflictArticle, ResearchEvidence, Source, SourceArticle, Story, StoryRevision, StorySource

router = APIRouter(prefix="/stories", tags=["story drafting"])
CONTENT_FIELDS = ("headline", "dek", "editorial_angle", "body_markdown", "author_name")
TRANSITIONS = {"draft": {"in_review"}, "in_review": {"draft", "approved"}, "approved": {"in_review", "published"}, "published": set()}


class StoryCreate(BaseModel):
    conflict_id: int
    headline: str = Field(min_length=5, max_length=500)
    dek: str | None = Field(default=None, max_length=2000)
    editorial_angle: str | None = Field(default=None, max_length=12000)
    body_markdown: str = Field(default="", max_length=100000)
    author_name: str | None = Field(default=None, max_length=200)


class StoryUpdate(BaseModel):
    headline: str | None = Field(default=None, min_length=5, max_length=500)
    dek: str | None = Field(default=None, max_length=2000)
    editorial_angle: str | None = Field(default=None, max_length=12000)
    body_markdown: str | None = Field(default=None, max_length=100000)
    author_name: str | None = Field(default=None, max_length=200)
    change_note: str | None = Field(default=None, max_length=1000)


class StoryTransition(BaseModel):
    target_status: str
    reviewer_name: str | None = Field(default=None, max_length=200)
    change_note: str | None = Field(default=None, max_length=1000)


class StorySourceCreate(BaseModel):
    source_article_id: int | None = None
    research_evidence_id: int | None = None
    usage_type: str = Field(default="context", pattern="^(supports|attributes|context|challenges)$")
    note: str | None = Field(default=None, max_length=2000)


def _require_story(db: Session, story_id: int) -> Story:
    story = db.get(Story, story_id)
    if story is None:
        raise HTTPException(404, "Story not found")
    return story


def _source_out(item: StorySource) -> dict:
    return {"id": item.id, "source_article_id": item.source_article_id, "research_evidence_id": item.research_evidence_id, "source_label": item.source_label, "source_url": item.source_url, "publisher": item.publisher, "usage_type": item.usage_type, "note": item.note, "added_at": item.added_at.isoformat() if item.added_at else None}


def _snapshot(db: Session, story: Story) -> dict:
    sources = db.scalars(select(StorySource).where(StorySource.story_id == story.id).order_by(StorySource.id)).all()
    return {"content": {key: getattr(story, key) for key in CONTENT_FIELDS}, "status": story.status, "source_references": [_source_out(item) for item in sources]}


def _record_revision(db: Session, story: Story, changed_by: str | None, change_note: str | None) -> None:
    latest = db.scalar(select(StoryRevision.revision_number).where(StoryRevision.story_id == story.id).order_by(StoryRevision.revision_number.desc()).limit(1))
    db.add(StoryRevision(story_id=story.id, revision_number=(latest or 0) + 1, snapshot=_snapshot(db, story), changed_by=changed_by, change_note=change_note))




MINIMUM_BODY_CHARACTERS = 100


def _publication_readiness(db: Session, story: Story) -> dict:
    sources = db.scalars(select(StorySource).where(StorySource.story_id == story.id)).all()
    body_characters = len("".join((story.body_markdown or "").split()))

    # Build an evidence profile from the preserved source references. This is
    # diagnostic, not a proxy for truth: publisher count alone cannot establish
    # independence, and source roles are editorial annotations.
    publishers = {
        (item.publisher or "").strip().casefold()
        for item in sources if (item.publisher or "").strip()
    }
    usage_counts = {
        usage: sum(1 for item in sources if item.usage_type == usage)
        for usage in ("supports", "attributes", "context", "challenges")
    }
    evidence_profile = {
        "source_count": len(sources),
        "unique_publishers": len(publishers),
        "article_sources": sum(1 for item in sources if item.source_article_id is not None),
        "research_sources": sum(1 for item in sources if item.research_evidence_id is not None),
        "usage_counts": usage_counts,
    }
    quality_warnings = []
    if len(sources) < 2:
        quality_warnings.append({
            "key": "limited_source_base",
            "message": "The story has fewer than two source references. Seek corroboration where practical; one source may still be appropriate for a clearly attributed account.",
        })
    if len(publishers) < 2:
        quality_warnings.append({
            "key": "limited_publisher_diversity",
            "message": "Fewer than two distinct publishers are represented. Multiple links from one publisher do not establish independent corroboration.",
        })
    if not usage_counts["challenges"]:
        quality_warnings.append({
            "key": "no_challenging_evidence",
            "message": "No source is marked as challenging the current account. Check for credible counter-evidence and material uncertainty; absence of a challenge is not proof none exists.",
        })
    if not usage_counts["attributes"]:
        quality_warnings.append({
            "key": "no_attributed_claims",
            "message": "No source is explicitly marked as attributing a claim to a person or institution. Make clear who is making disputed or unverified claims.",
        })

    checks = [
        {
            "key": "headline",
            "label": "Headline is present",
            "passed": bool(story.headline and len(story.headline.strip()) >= 5),
            "detail": "A clear headline is required.",
        },
        {
            "key": "body",
            "label": "Substantive story text",
            "passed": body_characters >= MINIMUM_BODY_CHARACTERS,
            "detail": f"{body_characters} non-whitespace characters; at least {MINIMUM_BODY_CHARACTERS} required.",
        },
        {
            "key": "sources",
            "label": "Source register",
            "passed": len(sources) > 0,
            "detail": f"{len(sources)} source reference(s) attached; at least one is required.",
        },
        {
            "key": "approval",
            "label": "Named editorial approval",
            "passed": story.status == "approved" and bool(story.approved_at) and bool((story.reviewer_name or "").strip()),
            "detail": "A reviewer must approve the story and be identified by name.",
        },
    ]
    return {
        "story_id": story.id,
        "status": story.status,
        "ready": all(item["passed"] for item in checks),
        "body_characters": body_characters,
        "source_count": len(sources),
        "evidence_profile": evidence_profile,
        "quality_warnings": quality_warnings,
        "checks": checks,
        "blocking_issues": [item["detail"] for item in checks if not item["passed"]],
    }


def _story_out(db: Session, story: Story) -> dict:
    sources = db.scalars(select(StorySource).where(StorySource.story_id == story.id).order_by(StorySource.id)).all()
    revisions = db.scalars(select(StoryRevision).where(StoryRevision.story_id == story.id).order_by(StoryRevision.revision_number.desc())).all()
    return {"id": story.id, "conflict_id": story.conflict_id, "headline": story.headline, "dek": story.dek, "editorial_angle": story.editorial_angle, "body_markdown": story.body_markdown, "status": story.status, "author_name": story.author_name, "reviewer_name": story.reviewer_name, "created_at": story.created_at, "updated_at": story.updated_at, "submitted_at": story.submitted_at, "approved_at": story.approved_at, "published_at": story.published_at, "sources": [_source_out(item) for item in sources], "revisions": [{"id": item.id, "revision_number": item.revision_number, "changed_by": item.changed_by, "change_note": item.change_note, "created_at": item.created_at} for item in revisions]}


@router.get("")
def list_stories(conflict_id: int | None = None, story_status: str | None = Query(default=None, alias="status"), db: Session = Depends(get_db)):
    query = select(Story).order_by(Story.updated_at.desc())
    if conflict_id is not None:
        query = query.where(Story.conflict_id == conflict_id)
    if story_status is not None:
        if story_status not in TRANSITIONS:
            raise HTTPException(422, "Unknown story status")
        query = query.where(Story.status == story_status)
    return [_story_out(db, item) for item in db.scalars(query).all()]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_story(payload: StoryCreate, db: Session = Depends(get_db)):
    if db.get(Conflict, payload.conflict_id) is None:
        raise HTTPException(404, "Conflict not found")
    story = Story(conflict_id=payload.conflict_id, headline=payload.headline.strip(), dek=payload.dek, editorial_angle=payload.editorial_angle, body_markdown=payload.body_markdown, author_name=payload.author_name, status="draft")
    db.add(story)
    db.flush()
    _record_revision(db, story, payload.author_name, "Initial draft")
    db.commit()
    db.refresh(story)
    return _story_out(db, story)


@router.get("/{story_id}")
def get_story(story_id: int, db: Session = Depends(get_db)):
    return _story_out(db, _require_story(db, story_id))


@router.get("/{story_id}/publication-readiness")
def get_publication_readiness(story_id: int, db: Session = Depends(get_db)):
    return _publication_readiness(db, _require_story(db, story_id))


@router.patch("/{story_id}")
def update_story(story_id: int, payload: StoryUpdate, db: Session = Depends(get_db)):
    story = _require_story(db, story_id)
    if story.status == "published":
        raise HTTPException(409, "Published stories are locked; create a new draft for corrections")
    updates = payload.model_dump(exclude_unset=True)
    change_note = updates.pop("change_note", None)
    if not any(key in CONTENT_FIELDS for key in updates):
        raise HTTPException(422, "Provide at least one story content field to update")
    for key, value in updates.items():
        setattr(story, key, value.strip() if key == "headline" and value else value)
    story.updated_at = datetime.now(timezone.utc)
    _record_revision(db, story, story.author_name, change_note or "Story content updated")
    db.commit()
    db.refresh(story)
    return _story_out(db, story)


@router.post("/{story_id}/transition")
def transition_story(story_id: int, payload: StoryTransition, db: Session = Depends(get_db)):
    story = _require_story(db, story_id)
    if payload.target_status not in TRANSITIONS.get(story.status, set()):
        raise HTTPException(409, f"Cannot move a {story.status} story to {payload.target_status}")
    if payload.target_status == "approved":
        if not (payload.reviewer_name or "").strip():
            raise HTTPException(409, "A named reviewer is required for approval")
        readiness = _publication_readiness(db, story)
        content_checks = [item for item in readiness["checks"] if item["key"] in {"headline", "body", "sources"}]
        blocked = [item["detail"] for item in content_checks if not item["passed"]]
        if blocked:
            raise HTTPException(409, {"message": "Story is not ready for editorial approval", "blocking_issues": blocked})
    elif payload.target_status == "published":
        readiness = _publication_readiness(db, story)
        if not readiness["ready"]:
            raise HTTPException(409, {"message": "Story is not ready for publication", "blocking_issues": readiness["blocking_issues"]})

    now = datetime.now(timezone.utc)
    if payload.target_status == "in_review":
        story.submitted_at = now
    elif payload.target_status == "approved":
        story.approved_at = now
        story.reviewer_name = payload.reviewer_name.strip()
    elif payload.target_status == "published":
        story.published_at = now
    story.status = payload.target_status
    story.updated_at = now
    _record_revision(db, story, payload.reviewer_name or story.author_name, payload.change_note or f"Status changed to {payload.target_status}")
    db.commit()
    db.refresh(story)
    return _story_out(db, story)


@router.post("/{story_id}/sources", status_code=status.HTTP_201_CREATED)
def add_story_source(story_id: int, payload: StorySourceCreate, db: Session = Depends(get_db)):
    story = _require_story(db, story_id)
    if story.status == "published":
        raise HTTPException(409, "Published stories are locked")
    if (payload.source_article_id is None) == (payload.research_evidence_id is None):
        raise HTTPException(422, "Provide exactly one source_article_id or research_evidence_id")
    if payload.source_article_id is not None:
        article = db.get(SourceArticle, payload.source_article_id)
        if article is None:
            raise HTTPException(404, "Source article not found")
        linked = db.scalar(select(ConflictArticle.id).where(ConflictArticle.conflict_id == story.conflict_id, ConflictArticle.article_id == article.id))
        if linked is None:
            raise HTTPException(422, "Article must be linked to this story's conflict")
        source = db.get(Source, article.source_id)
        label, url, publisher = article.title, article.canonical_url, ((source.publisher or source.name) if source else None)
        source_article_id, research_evidence_id = article.id, None
    else:
        evidence = db.get(ResearchEvidence, payload.research_evidence_id)
        if evidence is None:
            raise HTTPException(404, "Research evidence not found")
        if evidence.conflict_id != story.conflict_id:
            raise HTTPException(422, "Evidence must belong to this story's conflict")
        label, url, publisher = evidence.source_title, evidence.source_url, evidence.publisher
        source_article_id, research_evidence_id = None, evidence.id
    duplicate = db.scalar(select(StorySource.id).where(StorySource.story_id == story.id, StorySource.source_article_id == source_article_id if source_article_id is not None else StorySource.source_article_id.is_(None), StorySource.research_evidence_id == research_evidence_id if research_evidence_id is not None else StorySource.research_evidence_id.is_(None)))
    if duplicate is not None:
        raise HTTPException(409, "This source is already attached to the story")
    item = StorySource(story_id=story.id, source_article_id=source_article_id, research_evidence_id=research_evidence_id, source_label=label, source_url=url, publisher=publisher, usage_type=payload.usage_type, note=payload.note)
    db.add(item)
    story.updated_at = datetime.now(timezone.utc)
    db.flush()
    _record_revision(db, story, story.author_name, "Source reference added")
    db.commit()
    db.refresh(item)
    return _source_out(item)


@router.delete("/{story_id}/sources/{story_source_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_story_source(story_id: int, story_source_id: int, db: Session = Depends(get_db)):
    story = _require_story(db, story_id)
    if story.status == "published":
        raise HTTPException(409, "Published stories are locked")
    item = db.scalar(select(StorySource).where(StorySource.id == story_source_id, StorySource.story_id == story_id))
    if item is None:
        raise HTTPException(404, "Story source reference not found")
    db.delete(item)
    story.updated_at = datetime.now(timezone.utc)
    db.flush()
    _record_revision(db, story, story.author_name, "Source reference removed")
    db.commit()


@router.get("/{story_id}/revisions")
def list_story_revisions(story_id: int, db: Session = Depends(get_db)):
    _require_story(db, story_id)
    revisions = db.scalars(select(StoryRevision).where(StoryRevision.story_id == story_id).order_by(StoryRevision.revision_number.desc())).all()
    return [{"id": item.id, "revision_number": item.revision_number, "snapshot": item.snapshot, "changed_by": item.changed_by, "change_note": item.change_note, "created_at": item.created_at} for item in revisions]
