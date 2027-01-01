"""Read-only acceptance report for the live news-to-draft pipeline.

Run inside the backend container with:
    python -m app.pipeline_diagnostic

This command does not fetch feeds, call the AI provider, enqueue jobs, or publish content.
"""
import json
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.investigation import provider_status
from app.models import (
    Conflict, ConflictArticle, Source, SourceArticle, Story, StorySource, WorkerHeartbeat,
)
from app.source_independence import independent_source_counts


def build_pipeline_diagnostic(db: Session, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    heartbeat = db.scalar(
        select(WorkerHeartbeat).where(WorkerHeartbeat.worker_name == "rss-worker")
    )
    last_seen = heartbeat.last_seen_at if heartbeat else None
    if last_seen is not None and last_seen.tzinfo is None:
        last_seen = last_seen.replace(tzinfo=timezone.utc)
    heartbeat_age = max(0, int((now - last_seen).total_seconds())) if last_seen else None
    worker_online = heartbeat_age is not None and heartbeat_age <= 90

    enabled_feeds = db.scalar(
        select(func.count()).select_from(Source).where(Source.enabled.is_(True))
    ) or 0
    feed_rows = db.scalars(select(Source).where(Source.enabled.is_(True))).all()
    successful_feeds = sum(1 for source in feed_rows if source.last_success_at is not None)
    recent_successful_feeds = 0
    for source in feed_rows:
        last_success = source.last_success_at
        if last_success is None:
            continue
        if last_success.tzinfo is None:
            last_success = last_success.replace(tzinfo=timezone.utc)
        freshness_minutes = max(60, source.polling_interval_minutes * 2)
        if (now - last_success).total_seconds() <= freshness_minutes * 60:
            recent_successful_feeds += 1
    feed_errors = db.scalar(
        select(func.count()).select_from(Source).where(
            Source.enabled.is_(True), Source.last_error.is_not(None)
        )
    ) or 0
    article_count = db.scalar(select(func.count()).select_from(SourceArticle)) or 0

    conflict_rows = db.execute(
        select(Conflict.id, SourceArticle.canonical_url, Source.publisher, Source.name)
        .join(ConflictArticle, ConflictArticle.conflict_id == Conflict.id)
        .join(SourceArticle, SourceArticle.id == ConflictArticle.article_id)
        .join(Source, Source.id == SourceArticle.source_id)
        .where(Conflict.status.in_(["active", "review"]))
    ).all()
    conflict_sources = defaultdict(list)
    for conflict_id, article_url, publisher, source_name in conflict_rows:
        conflict_sources[conflict_id].append((article_url, publisher, source_name))
    multi_publisher_conflicts = sum(
        1 for rows in conflict_sources.values()
        if min(independent_source_counts(rows)) >= 2
    )

    draft_rows = db.execute(
        select(Story.id, SourceArticle.canonical_url, Source.publisher, Source.name)
        .join(Conflict, Conflict.id == Story.conflict_id)
        .join(StorySource, StorySource.story_id == Story.id)
        .join(SourceArticle, SourceArticle.id == StorySource.source_article_id)
        .join(Source, Source.id == SourceArticle.source_id)
        .where(
            Story.author_name == "AI Editorial Engine",
            Story.status == "draft",
            Conflict.status.in_(["active", "review"]),
        )
    ).all()
    draft_sources = defaultdict(list)
    for story_id, article_url, publisher, source_name in draft_rows:
        draft_sources[story_id].append((article_url, publisher, source_name))
    sourced_ai_drafts = sum(
        1 for rows in draft_sources.values()
        if min(independent_source_counts(rows)) >= 2
    )

    checks = {
        "ai_provider_configured": bool(provider_status()["configured"]),
        "worker_online": worker_online,
        "enabled_feeds_available": enabled_feeds > 0,
        "at_least_one_feed_fetched_recently": recent_successful_feeds > 0,
        "articles_collected": article_count > 0,
        "multi_publisher_conflict_available": multi_publisher_conflicts > 0,
        "sourced_ai_draft_from_multiple_publishers": sourced_ai_drafts > 0,
    }
    blockers = [name for name, passed in checks.items() if not passed]
    return {
        "generated_at": now.isoformat(),
        "status": "verified_sourced_draft_exists" if not blockers else "not_yet_verified",
        "checks": checks,
        "blockers": blockers,
        "worker": {
            "status": "online" if worker_online else ("stale" if heartbeat else "unknown"),
            "seconds_since_heartbeat": heartbeat_age,
            "last_error": heartbeat.last_error if heartbeat else None,
            "last_metrics": heartbeat.metrics if heartbeat else {},
        },
        "feeds": {
            "enabled": enabled_feeds,
            "successful_at_least_once": successful_feeds,
            "successful_recently": recent_successful_feeds,
            "currently_with_errors": feed_errors,
        },
        "articles_collected": article_count,
        "multi_publisher_conflicts": multi_publisher_conflicts,
        "sourced_ai_drafts_for_active_conflicts_with_two_publishers": sourced_ai_drafts,
        "source_independence_rule": "Requires at least two distinct normalized article URLs and two distinct publisher registrable domains; feed labels and duplicate RSS entries do not count as independent.",
        "safety": "Read-only diagnostic. It does not fetch, enqueue, call AI, edit drafts, or publish.",
    }


def main() -> None:
    with SessionLocal() as db:
        report = build_pipeline_diagnostic(db)
    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
