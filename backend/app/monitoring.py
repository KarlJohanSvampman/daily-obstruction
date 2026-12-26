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
            "investigation_checked_at": event.investigation_checked_at.isoformat() if event.investigation_checked_at else None,
            "investigation_conflict_ids": event.investigation_conflict_ids or [],
            "development_checked_at": event.development_checked_at.isoformat() if event.development_checked_at else None,
            "development_conflict_ids": event.development_conflict_ids or [],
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



def extract_developments_for_changes(db, limit: int = 100, provider=None) -> dict:
    """Prioritize changed articles for development extraction, once per linked conflict.

    Successful conflict handoffs are recorded per event. Failed extraction remains
    retryable; no proposed development is ever auto-confirmed.
    """
    from app.conflict_developments import extract_conflict_developments
    from app.core.config import settings

    configured = bool(
        settings.ai_api_base_url.strip() and settings.ai_api_key.strip()
        and settings.ai_model.strip()
    )
    if provider is None and not configured:
        return {"events_checked": 0, "conflicts_processed": 0, "developments_proposed": 0}

    events = db.scalars(
        select(SourceArticleChangeEvent)
        .where(
            SourceArticleChangeEvent.change_type == "content_updated",
            SourceArticleChangeEvent.development_checked_at.is_(None),
        )
        .order_by(SourceArticleChangeEvent.detected_at.asc(), SourceArticleChangeEvent.id.asc())
        .limit(max(1, min(limit, 500)))
    ).all()
    grouped: dict[int, dict] = {}
    event_conflicts: dict[int, list[int]] = {}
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
        event_conflicts[event.id] = list(conflict_ids)
        completed = set(event.development_conflict_ids or [])
        for conflict_id in conflict_ids:
            if conflict_id in completed:
                continue
            entry = grouped.setdefault(conflict_id, {"article_ids": set(), "event_ids": []})
            entry["article_ids"].add(event.source_article_id)
            entry["event_ids"].append(event.id)

    proposed = 0
    processed = 0
    for conflict_id, entry in grouped.items():
        # Raise on provider/retrieval errors so the event remains eligible for retry.
        count = extract_conflict_developments(
            db, provider=provider, limit=1, conflict_ids=[conflict_id],
            include_article_ids_by_conflict={conflict_id: entry["article_ids"]},
            raise_on_error=True,
        )
        proposed += count
        processed += 1
        for event_id in entry["event_ids"]:
            event = db.get(SourceArticleChangeEvent, event_id)
            if event is None:
                continue
            completed = set(event.development_conflict_ids or [])
            completed.add(conflict_id)
            event.development_conflict_ids = sorted(completed)
            if set(event_conflicts.get(event_id, [])) <= completed:
                event.development_checked_at = datetime.now(timezone.utc)
        db.commit()

    checked = 0
    for event in events:
        event = db.get(SourceArticleChangeEvent, event.id)
        if event is not None and not event_conflicts.get(event.id):
            event.development_checked_at = datetime.now(timezone.utc)
            checked += 1
    if checked:
        db.commit()
    completed_events = sum(
        1 for event in events
        if (current := db.get(SourceArticleChangeEvent, event.id)) is not None
        and current.development_checked_at is not None
    )
    return {
        "events_checked": completed_events,
        "conflicts_processed": processed,
        "developments_proposed": proposed,
    }
