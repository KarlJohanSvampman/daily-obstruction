"""Read-only newsroom view of material changes detected by feed monitoring."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import ConflictArticle, Source, SourceArticle, SourceArticleChangeEvent

router = APIRouter(prefix="/monitoring", tags=["monitoring"])


@router.get("/changes")
def list_detected_changes(
    source_id: int | None = None,
    conflict_id: int | None = None,
    since_hours: int = Query(default=72, ge=1, le=720),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Return observed feed-item revisions; these are signals, not verified developments."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=since_hours)
    query = (
        select(SourceArticleChangeEvent, SourceArticle, Source)
        .join(SourceArticle, SourceArticleChangeEvent.source_article_id == SourceArticle.id)
        .join(Source, SourceArticleChangeEvent.source_id == Source.id)
        .where(SourceArticleChangeEvent.detected_at >= cutoff)
    )
    if source_id is not None:
        query = query.where(SourceArticleChangeEvent.source_id == source_id)
    if conflict_id is not None:
        query = query.join(
            ConflictArticle, ConflictArticle.article_id == SourceArticle.id,
        ).where(ConflictArticle.conflict_id == conflict_id)
    rows = db.execute(
        query.order_by(SourceArticleChangeEvent.detected_at.desc()).limit(limit)
    ).all()
    results = []
    for event, article, source in rows:
        conflict_ids = db.scalars(
            select(ConflictArticle.conflict_id).where(ConflictArticle.article_id == article.id)
        ).all()
        results.append({
            "id": event.id,
            "change_type": event.change_type,
            "changed_fields": event.changed_fields,
            "before": event.before,
            "after": event.after,
            "detected_at": event.detected_at.isoformat(),
            "article": {
                "id": article.id,
                "title": article.title,
                "url": article.canonical_url,
                "published_at": article.published_at.isoformat() if article.published_at else None,
            },
            "source": {"id": source.id, "name": source.name, "publisher": source.publisher},
            "conflict_ids": conflict_ids,
        })
    return {
        "since": cutoff.isoformat(),
        "count": len(results),
        "changes": results,
        "interpretation": (
            "Feed-item revisions are monitoring signals only. They are not independent "
            "confirmation that the underlying event occurred or materially changed."
        ),
    }
