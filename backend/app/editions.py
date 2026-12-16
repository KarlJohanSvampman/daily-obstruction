import os
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Conflict, ConflictArticle, Edition, NewsworthinessAssessment, Source, SourceArticle, Story

router = APIRouter(prefix="/editions", tags=["publications"])
EDITION_TIMEZONE = ZoneInfo(os.getenv("EDITION_TIMEZONE", "Europe/Stockholm"))


class GenerateEdition(BaseModel):
    edition_type: str
    period_start: date | None = None


def edition_period(edition_type: str, requested_start: date | None = None) -> tuple[datetime, datetime]:
    if edition_type not in {"daily", "weekly"}:
        raise HTTPException(422, "edition_type must be daily or weekly")
    start_date = requested_start or datetime.now(EDITION_TIMEZONE).date()
    if edition_type == "weekly":
        start_date = start_date - timedelta(days=start_date.weekday())
        days = 7
    else:
        days = 1
    start = datetime.combine(start_date, time.min, tzinfo=EDITION_TIMEZONE)
    return start, start + timedelta(days=days)


def _iso(value):
    return value.isoformat() if value else None


def find_existing_edition(db: Session, edition_type: str, start: datetime) -> Edition | None:
    """Find current or legacy UTC-keyed editions for this local calendar period."""
    local_date = start.astimezone(EDITION_TIMEZONE).date()
    legacy_start = datetime.combine(local_date, time.min, tzinfo=timezone.utc)
    candidates = db.scalars(select(Edition).where(
        Edition.edition_type == edition_type,
        Edition.period_start.in_({start, legacy_start}),
    )).all()
    return next((item for item in candidates if item.period_start == start), candidates[0] if candidates else None)


def build_edition_content(db: Session, start: datetime, end: datetime, edition_type: str) -> dict:
    rows = db.execute(
        select(Conflict, SourceArticle, Source)
        .join(ConflictArticle, ConflictArticle.conflict_id == Conflict.id)
        .join(SourceArticle, SourceArticle.id == ConflictArticle.article_id)
        .join(Source, Source.id == SourceArticle.source_id)
        .where(SourceArticle.published_at >= start, SourceArticle.published_at < end)
        .order_by(SourceArticle.published_at.desc(), SourceArticle.id.desc())
    ).all()
    grouped: dict[int, dict] = {}
    for conflict, article, source in rows:
        item = grouped.setdefault(conflict.id, {
            "conflict_id": conflict.id, "title": conflict.title, "description": conflict.description,
            "article_count": 0, "outlets": set(), "articles": [],
        })
        item["article_count"] += 1
        item["outlets"].add(source.publisher or source.name)
        item["articles"].append({
            "article_id": article.id, "title": article.title, "url": article.canonical_url,
            "publisher": source.publisher or source.name, "source_name": source.name,
            "published_at": _iso(article.published_at), "summary": article.summary,
        })

    assessments = db.scalars(
        select(NewsworthinessAssessment).order_by(NewsworthinessAssessment.assessed_at.desc())
    ).all()
    latest_assessment = {}
    for assessment in assessments:
        latest_assessment.setdefault(assessment.conflict_id, assessment)
    published_stories = db.scalars(
        select(Story).where(Story.status == "published").order_by(Story.published_at.desc())
    ).all()
    stories_by_conflict = {}
    for story in published_stories:
        stories_by_conflict.setdefault(story.conflict_id, story)

    entries = []
    for conflict_id, item in grouped.items():
        assessment = latest_assessment.get(conflict_id)
        own_story = stories_by_conflict.get(conflict_id)
        item["outlets"] = sorted(item["outlets"])
        item["outlet_count"] = len(item["outlets"])
        item["newsworthiness_score"] = assessment.score if assessment else None
        item["assessment_rationale"] = assessment.rationale if assessment else None
        item["assessment_date"] = _iso(assessment.assessed_at) if assessment else None
        item["own_story"] = ({
            "id": own_story.id, "headline": own_story.headline, "url": f"/stories/{own_story.id}",
            "published_at": _iso(own_story.published_at),
        } if own_story else None)
        entries.append(item)

    entries.sort(key=lambda x: (x["article_count"], x["outlet_count"], x["title"].casefold()), reverse=True)
    underreported = [
        item for item in entries
        if item["newsworthiness_score"] is not None
        and item["newsworthiness_score"] >= 60
        and item["article_count"] <= 2
    ]
    return {
        "edition_type": edition_type,
        "period": {"start": _iso(start), "end_exclusive": _iso(end)},
        "coverage_note": "Counts describe articles collected from configured feeds during this period, not total real-world media coverage or importance.",
        "newsworthiness_note": "Newsworthiness is assessed independently of feed volume. A high article count is not evidence that a conflict matters more.",
        "most_covered": entries[:10],
        "underreported_signals": underreported[:10],
        "conflicts_in_period": len(entries),
        "articles_in_period": sum(item["article_count"] for item in entries),
        "outlets_in_period": len({outlet for item in entries for outlet in item["outlets"]}),
    }


def _edition_out(item: Edition) -> dict:
    return {
        "id": item.id, "edition_type": item.edition_type, "period_start": _iso(item.period_start),
        "period_end": _iso(item.period_end), "title": item.title, "summary": item.summary,
        "content": item.content, "status": item.status, "generated_at": _iso(item.generated_at),
        "published_at": _iso(item.published_at),
    }


def generate_edition_record(db: Session, edition_type: str, requested_start: date | None = None) -> Edition:
    """Create or refresh an unpublished edition snapshot for a complete period."""
    start, end = edition_period(edition_type, requested_start)
    existing = find_existing_edition(db, edition_type, start)
    if existing and existing.status == "published":
        raise HTTPException(409, "This edition is already published and cannot be regenerated")
    content = build_edition_content(db, start, end, edition_type)
    label = start.strftime("%B %d, %Y").replace(" 0", " ")
    title = (
        f"The Weekly Obstruction — week of {label}"
        if edition_type == "weekly"
        else f"The Daily Obstruction — {label}"
    )
    summary = (
        f"{content['articles_in_period']} monitored articles across "
        f"{content['outlets_in_period']} outlets covered "
        f"{content['conflicts_in_period']} tracked conflicts."
    )
    if existing:
        # Migrate an unpublished pre-timezone edition to the configured local period.
        existing.period_start = start
        existing.period_end, existing.title, existing.summary = end, title, summary
        existing.content, existing.generated_at = content, datetime.now(timezone.utc)
        edition = existing
    else:
        edition = Edition(
            edition_type=edition_type, period_start=start, period_end=end,
            title=title, summary=summary, content=content, status="draft",
        )
        db.add(edition)
    db.commit()
    db.refresh(edition)
    return edition


@router.post("/generate", status_code=status.HTTP_201_CREATED)
def generate_edition(payload: GenerateEdition, db: Session = Depends(get_db)):
    return _edition_out(generate_edition_record(db, payload.edition_type, payload.period_start))


@router.get("")
def list_editions(edition_type: str | None = Query(default=None, pattern="^(daily|weekly)$"),
                  db: Session = Depends(get_db)):
    query = select(Edition).order_by(Edition.period_start.desc(), Edition.id.desc())
    if edition_type:
        query = query.where(Edition.edition_type == edition_type)
    return [_edition_out(item) for item in db.scalars(query.limit(100)).all()]


@router.get("/{edition_id}")
def get_edition(edition_id: int, db: Session = Depends(get_db)):
    item = db.get(Edition, edition_id)
    if item is None:
        raise HTTPException(404, "Edition not found")
    return _edition_out(item)


@router.post("/{edition_id}/publish")
def publish_edition(edition_id: int, db: Session = Depends(get_db)):
    item = db.get(Edition, edition_id)
    if item is None:
        raise HTTPException(404, "Edition not found")
    if item.status == "published":
        return _edition_out(item)
    item.status = "published"
    item.published_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(item)
    return _edition_out(item)
