"""Persistent daily snapshots and comparative media-attention triage.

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
    NewsworthinessAssessment, SourceArticle,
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


def build_publisher_breakdown(articles: list) -> list[dict]:
    """Summarise observed publishers while separating syndicated copies."""
    grouped: dict[str, dict] = {}
    seen_hashes: set[str] = set()
    for article in articles:
        source = getattr(article, "source", None)
        publisher = ((getattr(source, "publisher", None) or getattr(source, "name", None) or "Unknown publisher").strip())
        key = publisher.casefold()
        row = grouped.setdefault(key, {
            "publisher": publisher, "article_count": 0,
            "unique_reporting_articles": 0, "repeated_article_count": 0,
        })
        row["article_count"] += 1
        content_hash = getattr(article, "content_hash", None)
        if content_hash and len(content_hash) == 64:
            if content_hash in seen_hashes:
                row["repeated_article_count"] += 1
            else:
                seen_hashes.add(content_hash)
                row["unique_reporting_articles"] += 1
        else:
            row["unique_reporting_articles"] += 1
    return sorted(grouped.values(), key=lambda row: (-row["unique_reporting_articles"], row["publisher"].casefold()))


def _percentile_ranks(values: dict[int, float]) -> dict[int, float]:
    """Average-rank percentiles; tied values receive the same percentile."""
    if not values:
        return {}
    ordered = sorted(values.items(), key=lambda item: item[1])
    ranks: dict[int, float] = {}
    index = 0
    count = len(ordered)
    while index < count:
        end = index + 1
        while end < count and ordered[end][1] == ordered[index][1]:
            end += 1
        # Midpoint rank, expressed on a 0-100 scale. A single item is neutral.
        percentile = 50.0 if count == 1 else ((index + end - 1) / 2) / (count - 1) * 100
        for conflict_id, _ in ordered[index:end]:
            ranks[conflict_id] = round(percentile, 1)
        index = end
    return ranks


def build_attention_discrepancy(records: list[dict], minimum_snapshot_days: int = 7) -> dict:
    """Compare within-cohort percentiles without treating missing data as zero."""
    comparable = [
        item for item in records
        if item.get("newsworthiness_score") is not None
        and item.get("snapshot_days", 0) >= minimum_snapshot_days
    ]
    news_ranks = _percentile_ranks({
        item["conflict_id"]: float(item["newsworthiness_score"]) for item in comparable
    })
    attention_ranks = _percentile_ranks({
        item["conflict_id"]: float(item["unique_reporting_articles"]) for item in comparable
    })
    output = []
    for item in records:
        row = dict(item)
        conflict_id = item["conflict_id"]
        if conflict_id not in news_ranks or conflict_id not in attention_ranks:
            row.update({
                "newsworthiness_percentile": None,
                "attention_percentile": None,
                "discrepancy": None,
                "triage_signal": "insufficient_data",
            })
        else:
            news_rank = news_ranks[conflict_id]
            attention_rank = attention_ranks[conflict_id]
            discrepancy = round(news_rank - attention_rank, 1)
            signal = (
                "potentially_undercovered" if discrepancy >= 25
                else "potentially_overcovered" if discrepancy <= -25
                else "roughly_proportional"
            )
            row.update({
                "newsworthiness_percentile": news_rank,
                "attention_percentile": attention_rank,
                "discrepancy": discrepancy,
                "triage_signal": signal,
            })
        output.append(row)
    output.sort(
        key=lambda item: (
            item["discrepancy"] is None,
            -(item["discrepancy"] or 0),
            item["title"].casefold(),
        )
    )
    return {
        "comparison_basis": "Percentile ranks within the currently comparable active/review conflict cohort.",
        "minimum_snapshot_days": minimum_snapshot_days,
        "comparable_conflict_count": len(comparable),
        "items": output,
        "caveat": (
            "This is an editorial triage signal, not evidence of media bias, "
            "neglect or objective importance. Newsworthiness scores are editorial "
            "assessments; attention reflects only configured feeds. Repeated "
            "syndicated articles are excluded from unique reporting volume. "
            "Missing assessments or insufficient snapshot history are not scored."
        ),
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


@router.get("/attention-discrepancy")
def attention_discrepancy(
    days: int = Query(default=30, ge=7, le=365),
    minimum_snapshot_days: int = Query(default=7, ge=1, le=365),
    db: Session = Depends(get_db),
):
    """Rank current conflicts by the gap between assessed significance and feed attention."""
    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=days - 1)
    conflicts = db.scalars(
        select(Conflict)
        .where(Conflict.status.in_({"active", "review"}))
        .order_by(Conflict.title.asc())
    ).all()
    conflict_ids = [item.id for item in conflicts]
    if not conflict_ids:
        return build_attention_discrepancy([], minimum_snapshot_days)

    assessments = db.scalars(
        select(NewsworthinessAssessment)
        .where(NewsworthinessAssessment.conflict_id.in_(conflict_ids))
        .order_by(NewsworthinessAssessment.assessed_at.desc(), NewsworthinessAssessment.id.desc())
    ).all()
    latest = {}
    for assessment in assessments:
        latest.setdefault(assessment.conflict_id, assessment)

    snapshots = db.scalars(
        select(DailyMediaAttentionSnapshot).where(
            DailyMediaAttentionSnapshot.conflict_id.in_(conflict_ids),
            DailyMediaAttentionSnapshot.snapshot_date >= start,
            DailyMediaAttentionSnapshot.snapshot_date <= today,
        )
    ).all()
    grouped: dict[int, list] = {}
    for snapshot in snapshots:
        grouped.setdefault(snapshot.conflict_id, []).append(snapshot)

    records = []
    for conflict in conflicts:
        history = grouped.get(conflict.id, [])
        assessment = latest.get(conflict.id)
        records.append({
            "conflict_id": conflict.id,
            "title": conflict.title,
            "status": conflict.status,
            "newsworthiness_score": assessment.score if assessment else None,
            "assessment_at": assessment.assessed_at.isoformat() if assessment else None,
            "snapshot_days": len(history),
            "unique_reporting_articles": sum(
                max(0, item.article_count - item.repeated_article_count) for item in history
            ),
            # Sum of daily outlet counts is outlet-days, not distinct outlets.
            "outlet_days": sum(item.unique_outlet_count for item in history),
            "window_days": days,
        })
    return build_attention_discrepancy(records, minimum_snapshot_days)



@router.get("/conflicts/{conflict_id}/attention-detail")
def conflict_attention_detail(
    conflict_id: int,
    days: int = Query(default=30, ge=7, le=365),
    db: Session = Depends(get_db),
):
    """Expose the article and publisher evidence behind a conflict's attention totals."""
    conflict = db.scalar(
        select(Conflict).where(Conflict.id == conflict_id).options(
            selectinload(Conflict.article_links)
            .selectinload(ConflictArticle.article)
            .selectinload(SourceArticle.source)
        )
    )
    if conflict is None:
        raise HTTPException(404, "Conflict not found")

    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=days - 1)
    articles = []
    for link in conflict.article_links:
        article = link.article
        published = _as_utc(article.published_at)
        if published is None or published.date() < start or published.date() > today:
            continue
        source = article.source
        articles.append({
            "id": article.id,
            "title": article.title,
            "url": article.canonical_url,
            "published_at": published.isoformat(),
            "publisher": (source.publisher or source.name) if source else "Unknown publisher",
            "source_name": source.name if source else "Unknown source",
            "content_hash": article.content_hash,
        })
    articles.sort(key=lambda item: (item["published_at"], item["id"]), reverse=True)

    snapshots = db.scalars(
        select(DailyMediaAttentionSnapshot).where(
            DailyMediaAttentionSnapshot.conflict_id == conflict_id,
            DailyMediaAttentionSnapshot.snapshot_date >= start,
            DailyMediaAttentionSnapshot.snapshot_date <= today,
        ).order_by(DailyMediaAttentionSnapshot.snapshot_date.asc())
    ).all()
    history = [_snapshot_out(item) for item in snapshots]
    known_days = {item.snapshot_date for item in snapshots}
    missing_days = [
        (start + timedelta(days=offset)).isoformat()
        for offset in range(days)
        if start + timedelta(days=offset) not in known_days
    ]
    publisher_rows = build_publisher_breakdown([
        link.article for link in conflict.article_links
        if _as_utc(link.article.published_at) is not None
        and start <= _as_utc(link.article.published_at).date() <= today
    ])
    return {
        "conflict_id": conflict.id,
        "title": conflict.title,
        "window_days": days,
        "period_start": start.isoformat(),
        "period_end": today.isoformat(),
        "article_count": len(articles),
        "unique_reporting_articles": sum(row["unique_reporting_articles"] for row in publisher_rows),
        "repeated_article_count": sum(row["repeated_article_count"] for row in publisher_rows),
        "outlet_days": sum(item.unique_outlet_count for item in snapshots),
        "publishers": publisher_rows,
        "articles": articles[:100],
        "articles_truncated": len(articles) > 100,
        "snapshot_history": history,
        "missing_snapshot_days": missing_days,
        "caveat": (
            "This is observed reporting from configured feeds, not a census of all media. "
            "Publisher names are taken from feed metadata. Identical content hashes are "
            "treated as repeated copies where available; articles without hashes cannot "
            "be checked for syndication. Missing snapshot days are unknown, not zero."
        ),
    }
