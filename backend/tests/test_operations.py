from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models import WorkerHeartbeat
from app.operations import operations_status


def make_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    return engine, Session(engine)


def test_operations_status_reports_unknown_worker_before_first_heartbeat():
    engine, db = make_session()
    try:
        result = operations_status(db, now=datetime(2026, 12, 16, tzinfo=timezone.utc))
        assert result["worker"]["status"] == "unknown"
        assert result["worker"]["seconds_since_heartbeat"] is None
        assert result["sources"] == {"total": 0, "enabled": 0, "enabled_with_errors": 0}
        assert result["pipeline"]["articles"] == 0
    finally:
        db.close()
        engine.dispose()


def test_operations_status_marks_recent_worker_online_and_exposes_metrics():
    engine, db = make_session()
    try:
        now = datetime(2026, 12, 16, tzinfo=timezone.utc)
        db.add(WorkerHeartbeat(
            worker_name="rss-worker",
            last_seen_at=now - timedelta(seconds=35),
            last_success_at=now - timedelta(seconds=35),
            cycle_duration_seconds=0.42,
            metrics={"sources_polled": 2, "editions_generated": 1},
        ))
        db.commit()
        result = operations_status(db, now=now)
        assert result["worker"]["status"] == "online"
        assert result["worker"]["seconds_since_heartbeat"] == 35
        assert result["worker"]["metrics"]["sources_polled"] == 2
        assert result["worker"]["last_error"] is None
    finally:
        db.close()
        engine.dispose()


def test_operations_status_marks_old_worker_stale_and_keeps_last_error():
    engine, db = make_session()
    try:
        now = datetime(2026, 12, 16, tzinfo=timezone.utc)
        db.add(WorkerHeartbeat(
            worker_name="rss-worker",
            last_seen_at=now - timedelta(seconds=150),
            last_error="temporary database timeout",
            metrics={},
        ))
        db.commit()
        result = operations_status(db, now=now)
        assert result["worker"]["status"] == "stale"
        assert result["worker"]["last_error"] == "temporary database timeout"
    finally:
        db.close()
        engine.dispose()


def test_operations_status_reports_investigation_queue_and_ai_draft_counts():
    from app.models import Conflict, InvestigationJob, Story

    engine, db = make_session()
    try:
        conflict = Conflict(title="River allocation dispute", description="A dispute over water allocation.")
        db.add(conflict)
        db.flush()
        db.add_all([
            InvestigationJob(conflict_id=conflict.id, request_hash="queued", status="queued", input_snapshot={}),
            InvestigationJob(conflict_id=conflict.id, request_hash="failed", status="failed", input_snapshot={}),
            Story(conflict_id=conflict.id, headline="AI sourced draft", body_markdown="Draft text",
                  author_name="AI Editorial Engine", status="draft"),
            Story(conflict_id=conflict.id, headline="Human draft", body_markdown="Draft text",
                  author_name="Editor", status="draft"),
        ])
        db.commit()

        result = operations_status(db, now=datetime(2026, 12, 16, tzinfo=timezone.utc))
        assert result["investigations"] == {
            "queued": 1, "running": 0, "completed": 0, "failed": 1,
        }
        assert result["pipeline"]["ai_generated_drafts"] == 1
        assert result["pipeline"]["draft_stories"] == 2
    finally:
        db.close()
        engine.dispose()