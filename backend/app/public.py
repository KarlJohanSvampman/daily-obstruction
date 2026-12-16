from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Conflict, ConflictArticle, Edition, Source, SourceArticle, Story, StorySource

router = APIRouter(prefix="/public", tags=["public newspaper"])


def _published_story(db: Session, story_id: int) -> Story:
    story = db.scalar(select(Story).where(Story.id == story_id, Story.status == "published"))
    if story is None:
        raise HTTPException(404, "Published story not found")
    return story


def _story_out(db: Session, story: Story) -> dict:
    conflict = db.get(Conflict, story.conflict_id)
    sources = db.scalars(select(StorySource).where(StorySource.story_id == story.id).order_by(StorySource.id)).all()
    return {
        "id": story.id, "conflict_id": story.conflict_id,
        "conflict_title": conflict.title if conflict else None,
        "headline": story.headline, "dek": story.dek, "body_markdown": story.body_markdown,
        "author_name": story.author_name, "published_at": story.published_at,
        "sources": [{"id": item.id, "label": item.source_label, "url": item.source_url,
            "publisher": item.publisher, "usage_type": item.usage_type, "note": item.note} for item in sources],
    }


def _edition_out(item: Edition) -> dict:
    return {"id": item.id, "edition_type": item.edition_type, "period_start": item.period_start,
        "period_end": item.period_end, "title": item.title, "summary": item.summary,
        "content": item.content, "published_at": item.published_at}


def _conflict_out(db: Session, conflict: Conflict) -> dict:
    stories = db.scalars(select(Story).where(Story.conflict_id == conflict.id, Story.status == "published")
        .order_by(Story.published_at.desc())).all()
    links = db.execute(select(SourceArticle, Source)
        .join(ConflictArticle, ConflictArticle.article_id == SourceArticle.id)
        .join(Source, Source.id == SourceArticle.source_id)
        .where(ConflictArticle.conflict_id == conflict.id)
        .order_by(SourceArticle.published_at.desc().nullslast(), SourceArticle.id.desc())).all()
    return {"id": conflict.id, "title": conflict.title, "description": conflict.description,
        "stories": [_story_out(db, story) for story in stories],
        "articles": [{"id": article.id, "title": article.title, "url": article.canonical_url,
            "publisher": source.publisher or source.name, "published_at": article.published_at}
            for article, source in links]}


@router.get("/home")
def public_home(db: Session = Depends(get_db)):
    editions = db.scalars(select(Edition).where(Edition.status == "published")
        .order_by(Edition.period_start.desc(), Edition.id.desc()).limit(6)).all()
    stories = db.scalars(select(Story).where(Story.status == "published")
        .order_by(Story.published_at.desc(), Story.id.desc()).limit(8)).all()
    latest_daily = next((item for item in editions if item.edition_type == "daily"), None)
    return {"latest_editions": [_edition_out(item) for item in editions],
        "latest_stories": [_story_out(db, item) for item in stories],
        "latest_daily": _edition_out(latest_daily) if latest_daily else None}


@router.get("/editions")
def public_editions(edition_type: str | None = Query(default=None, pattern="^(daily|weekly)$"),
                    db: Session = Depends(get_db)):
    query = select(Edition).where(Edition.status == "published").order_by(Edition.period_start.desc(), Edition.id.desc())
    if edition_type:
        query = query.where(Edition.edition_type == edition_type)
    return [_edition_out(item) for item in db.scalars(query.limit(100)).all()]


@router.get("/editions/{edition_id}")
def public_edition(edition_id: int, db: Session = Depends(get_db)):
    item = db.scalar(select(Edition).where(Edition.id == edition_id, Edition.status == "published"))
    if item is None:
        raise HTTPException(404, "Published edition not found")
    return _edition_out(item)


@router.get("/stories")
def public_stories(limit: int = 50, db: Session = Depends(get_db)):
    rows = db.scalars(select(Story).where(Story.status == "published")
        .order_by(Story.published_at.desc(), Story.id.desc()).limit(min(max(limit, 1), 100))).all()
    return [_story_out(db, item) for item in rows]


@router.get("/stories/{story_id}")
def public_story(story_id: int, db: Session = Depends(get_db)):
    return _story_out(db, _published_story(db, story_id))


@router.get("/conflicts")
def public_conflicts(db: Session = Depends(get_db)):
    visible_ids = select(Story.conflict_id).where(Story.status == "published").distinct()
    rows = db.scalars(select(Conflict).where(Conflict.id.in_(visible_ids))
        .order_by(Conflict.updated_at.desc())).all()
    return [_conflict_out(db, item) for item in rows]


@router.get("/conflicts/{conflict_id}")
def public_conflict(conflict_id: int, db: Session = Depends(get_db)):
    conflict = db.get(Conflict, conflict_id)
    if conflict is None:
        raise HTTPException(404, "Conflict not found")
    has_public_story = db.scalar(select(Story.id).where(
        Story.conflict_id == conflict_id, Story.status == "published").limit(1))
    if has_public_story is None:
        raise HTTPException(404, "Public conflict dossier not found")
    return _conflict_out(db, conflict)
