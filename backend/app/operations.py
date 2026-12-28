from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.investigation import provider_status
from app.models import (
    Conflict, ConflictArticle, Edition, InvestigationJob, NewsworthinessAssessment, Source, SourceArticle, Story, WorkerHeartbeat,
)

router = APIRouter(prefix="/operations", tags=["operations"])


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def operations_status(db: Session, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    count = lambda model, *conditions: db.scalar(
        select(func.count()).select_from(model).where(*conditions)
    )
    total_sources = count(Source)
    enabled_sources = count(Source, Source.enabled.is_(True))
    source_errors = count(Source, Source.enabled.is_(True), Source.last_error.is_not(None))
    heartbeat = db.scalar(
        select(WorkerHeartbeat).where(WorkerHeartbeat.worker_name == "rss-worker")
    )
    last_seen = _utc(heartbeat.last_seen_at) if heartbeat else None
    age = max(0, int((now - last_seen).total_seconds())) if last_seen else None
    worker_state = "unknown" if age is None else ("online" if age <= 90 else "stale")
    latest_edition = db.scalar(select(Edition).order_by(Edition.generated_at.desc()).limit(1))
    investigations = {
        state: count(InvestigationJob, InvestigationJob.status == state)
        for state in ("queued", "running", "completed", "failed")
    }
    ai_draft_count = count(Story, Story.author_name == "AI Editorial Engine")
    last_ai_draft_at = db.scalar(
        select(func.max(Story.created_at)).where(Story.author_name == "AI Editorial Engine")
    )
    ai_provider = provider_status()
    multi_publisher_conflict = db.scalar(
        select(Conflict.id)
        .join(ConflictArticle, ConflictArticle.conflict_id == Conflict.id)
        .join(SourceArticle, SourceArticle.id == ConflictArticle.article_id)
        .join(Source, Source.id == SourceArticle.source_id)
        .where(Conflict.status.in_(["active", "review"]))
        .group_by(Conflict.id)
        .having(func.count(func.distinct(func.coalesce(func.nullif(Source.publisher, ""), Source.name))) >= 2)
        .limit(1)
    )
    readiness_checks = {
        "ai_provider_configured": bool(ai_provider["configured"]),
        "worker_online": worker_state == "online",
        "enabled_feeds_available": enabled_sources > 0,
        "news_articles_collected": (count(SourceArticle) or 0) > 0,
        "active_conflicts_available": (count(Conflict, Conflict.status.in_(["active", "review"])) or 0) > 0,
        "multi_publisher_conflict_available": multi_publisher_conflict is not None,
    }
    readiness_blockers = [name for name, passed in readiness_checks.items() if not passed]
    pipeline_ready = not readiness_blockers
    article_generation_proven = ai_draft_count > 0
    return {
        "generated_at": now.isoformat(),
        "worker": {
            "name": "rss-worker",
            "status": worker_state,
            "last_seen_at": last_seen.isoformat() if last_seen else None,
            "last_success_at": _utc(heartbeat.last_success_at).isoformat()
            if heartbeat and heartbeat.last_success_at else None,
            "seconds_since_heartbeat": age,
            "last_error": heartbeat.last_error if heartbeat else None,
            "cycle_duration_seconds": heartbeat.cycle_duration_seconds if heartbeat else None,
            "metrics": heartbeat.metrics if heartbeat else {},
        },
        "sources": {
            "total": total_sources,
            "enabled": enabled_sources,
            "enabled_with_errors": source_errors,
        },
        "pipeline": {
            "articles": count(SourceArticle),
            "active_conflicts": count(Conflict, Conflict.status == "active"),
            "assessments": count(NewsworthinessAssessment),
            "draft_stories": count(Story, Story.status == "draft"),
            "stories_in_review": count(Story, Story.status == "in_review"),
            "published_stories": count(Story, Story.status == "published"),
            "draft_editions": count(Edition, Edition.status == "draft"),
            "published_editions": count(Edition, Edition.status == "published"),
            "ai_generated_drafts": count(Story, Story.author_name == "AI Editorial Engine"),
        },
        "investigations": investigations,
        "readiness": {
            "status": "proven" if article_generation_proven else ("ready_for_first_draft" if pipeline_ready else "blocked"),
            "current_readiness": pipeline_ready,
            "checks": readiness_checks,
            "blockers": readiness_blockers,
            "article_generation_proven": article_generation_proven,
            "ai_generated_drafts": ai_draft_count,
            "last_ai_draft_at": _utc(last_ai_draft_at).isoformat() if last_ai_draft_at else None,
            "provider": ai_provider,
            "note": "A generated draft proves the AI handoff only; live-feed quality and editorial suitability still require review.",
        },
        "latest_edition": {
            "id": latest_edition.id,
            "title": latest_edition.title,
            "status": latest_edition.status,
            "generated_at": _utc(latest_edition.generated_at).isoformat(),
        } if latest_edition else None,
    }


@router.get("/status")
def get_operations_status(db: Session = Depends(get_db)):
    return operations_status(db)
