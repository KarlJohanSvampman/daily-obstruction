"""Read-only newsroom view of material changes detected by feed monitoring."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Conflict, ConflictArticle, Source, SourceArticle, SourceArticleChangeEvent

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



def queue_investigations_for_changes(db: Session, limit: int = 100) -> dict:
    """Queue fresh snapshots for linked active conflicts affected by article content revisions.

    Feed metadata corrections are ignored. The event is marked checked only after all
    relevant queue operations succeed; the queue itself deduplicates identical snapshots.
    """
    from app.investigation import enqueue_for_all_editions

    events = db.scalars(
        select(SourceArticleChangeEvent)
        .where(
            SourceArticleChangeEvent.change_type == "content_updated",
            SourceArticleChangeEvent.investigation_checked_at.is_(None),
        )
        .order_by(SourceArticleChangeEvent.detected_at.asc(), SourceArticleChangeEvent.id.asc())
        .limit(max(1, min(limit, 500)))
    ).all()
    checked = 0
    queued_conflicts: set[int] = set()
    for event in events:
        conflict_ids = db.scalars(
            select(Conflict.id)
            .join(ConflictArticle, ConflictArticle.conflict_id == Conflict.id)
            .where(
                ConflictArticle.article_id == event.source_article_id,
                Conflict.status.in_({"active", "review"}),
            )
            .order_by(Conflict.id)
        ).all()
        for conflict_id in conflict_ids:
            enqueue_for_all_editions(db, conflict_id)
            queued_conflicts.add(conflict_id)
        event.investigation_conflict_ids = list(conflict_ids)
        event.investigation_checked_at = datetime.now(timezone.utc)
        checked += 1
    if checked:
        db.commit()
    return {
        "events_checked": checked,
        "conflicts_queued": len(queued_conflicts),
    }
