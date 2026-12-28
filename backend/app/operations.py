from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import (
    Conflict, Edition, InvestigationJob, NewsworthinessAssessment, Source, SourceArticle, Story, WorkerHeartbeat,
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
