"""Persistent daily snapshots of monitored-media attention.

Attention is measured independently from real-world significance. Repeated
syndicated material is exposed rather than silently treated as independent
coverage, and only editor-confirmed developments count as confirmed changes.
"""
from collections import Counter
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models import (
    Conflict, ConflictArticle, ConflictDevelopment, DailyMediaAttentionSnapshot,
    DevelopmentArticle, Source, SourceArticle,
)

router = APIRouter(tags=["media attention"])


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def build_daily_attention_snapshot(conflict_id: int, articles: list, developments: list, day: date) -> dict:
    """Aggregate one UTC day; repeated hashes count as repeats, not unique reporting."""
    dated = []
    for article in articles:
        published = _as_utc(article.published_at)
        if published and published.date() == day:
            dated.append(article)

    outlets = {
        ((article.source.publisher or article.source.name).strip().casefold())
        for article in dated if article.source
    }
    hashes = Counter(
        article.content_hash for article in dated
        if article.content_hash and len(article.content_hash) == 64
    )
    repeated = sum(count - 1 for count in hashes.values() if count > 1)
    confirmed = 0
    proposed = 0
    for development in developments:
        occurred = _as_utc(development.occurred_at)
        if occurred is None or occurred.date() != day:
            continue
        if development.status == "confirmed":
            confirmed += 1
        elif development.status == "proposed":
            proposed += 1
    return {
        "conflict_id": conflict_id,
        "snapshot_date": day,
        "article_count": len(dated),
        "unique_outlet_count": len(outlets),
        "repeated_article_count": repeated,
        "confirmed_development_count": confirmed,
        "proposed_development_count": proposed,
    }


def snapshot_daily_media_attention(db: Session, now: datetime | None = None, refresh_minutes: int = 15) -> int:
    """Refresh today's snapshots periodically; safe to call on every worker cycle."""
    now = _as_utc(now or datetime.now(timezone.utc))
    day = now.date()
    conflicts = db.scalars(
        select(Conflict).where(Conflict.status.in_({"active", "review"}))
        .options(
            selectinload(Conflict.article_links)
            .selectinload(ConflictArticle.article)
            .selectinload(SourceArticle.source)
        )
    ).all()
    refreshed = 0
    for conflict in conflicts:
        existing = db.scalar(select(DailyMediaAttentionSnapshot).where(
            DailyMediaAttentionSnapshot.conflict_id == conflict.id,
            DailyMediaAttentionSnapshot.snapshot_date == day,
        ))
        if existing and _as_utc(existing.updated_at) and now - _as_utc(existing.updated_at) < timedelta(minutes=refresh_minutes):
            continue
        developments = db.scalars(select(ConflictDevelopment).where(
            ConflictDevelopment.conflict_id == conflict.id,
        )).all()
        articles = [link.article for link in conflict.article_links]
        values = build_daily_attention_snapshot(conflict.id, articles, developments, day)
        if existing is None:
            existing = DailyMediaAttentionSnapshot(**values)
            db.add(existing)
        else:
            for key, value in values.items():
                setattr(existing, key, value)
            existing.updated_at = now
        refreshed += 1
    if refreshed:
        db.commit()
    return refreshed


def _snapshot_out(item: DailyMediaAttentionSnapshot) -> dict:
    return {
        "date": item.snapshot_date.isoformat(),
        "article_count": item.article_count,
        "unique_outlet_count": item.unique_outlet_count,
        "repeated_article_count": item.repeated_article_count,
        "confirmed_development_count": item.confirmed_development_count,
        "proposed_development_count": item.proposed_development_count,
        "updated_at": item.updated_at.isoformat() if item.updated_at else None,
    }


@router.get("/conflicts/{conflict_id}/attention-trend")
def conflict_attention_trend(
    conflict_id: int,
    days: int = Query(default=30, ge=7, le=365),
    db: Session = Depends(get_db),
):
    if db.get(Conflict, conflict_id) is None:
        raise HTTPException(404, "Conflict not found")
    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=days - 1)
    rows = db.scalars(
        select(DailyMediaAttentionSnapshot)
        .where(
            DailyMediaAttentionSnapshot.conflict_id == conflict_id,
            DailyMediaAttentionSnapshot.snapshot_date >= start,
            DailyMediaAttentionSnapshot.snapshot_date <= today,
        )
        .order_by(DailyMediaAttentionSnapshot.snapshot_date.asc())
    ).all()
    by_date = {item.snapshot_date: item for item in rows}
    daily = []
    for offset in range(days):
        current = start + timedelta(days=offset)
        item = by_date.get(current)
        daily.append(_snapshot_out(item) if item else {
            "date": current.isoformat(), "article_count": 0, "unique_outlet_count": 0,
            "repeated_article_count": 0, "confirmed_development_count": 0,
            "proposed_development_count": 0, "updated_at": None,
        })
    totals = {
        key: sum(item[key] for item in daily)
        for key in ("article_count", "repeated_article_count", "confirmed_development_count", "proposed_development_count")
    }
    return {
        "conflict_id": conflict_id,
        "window_days": days,
        "snapshot_coverage_days": sum(1 for item in daily if item["updated_at"]),
        "totals": totals,
        "daily": daily,
        "caveat": "Snapshots measure reporting in configured feeds, not real-world importance. Missing snapshot days mean no historical snapshot was recorded, not zero coverage.",
    }
