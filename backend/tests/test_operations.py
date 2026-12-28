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


def test_operations_status_marks_article_pipeline_proven_only_after_ai_draft(monkeypatch):
    import app.operations as operations
    from app.models import Conflict, ConflictArticle, Source, SourceArticle, Story

    monkeypatch.setattr(operations, "provider_status", lambda: {
        "configured": True, "provider": "openai-compatible", "model": "test-model", "message": None,
    })
    engine, db = make_session()
    try:
        now = datetime(2026, 12, 16, tzinfo=timezone.utc)
        source = Source(name="Example News", publisher="Example Media", feed_url="https://example.com/rss", enabled=True)
        source_two = Source(name="Second News", publisher="Second Media", feed_url="https://second.example/rss", enabled=True)
        conflict = Conflict(title="Water allocation dispute", description="A dispute over water.", status="active")
        db.add_all([source, source_two, conflict])
        db.flush()
        article = SourceArticle(
            source_id=source.id, title="Water allocation decision", canonical_url="https://example.com/story",
        )
        article_two = SourceArticle(
            source_id=source_two.id, title="Water allocation decision", canonical_url="https://second.example/story",
        )
        db.add_all([article, article_two])
        db.flush()
        db.add_all([
            ConflictArticle(conflict_id=conflict.id, article_id=article.id, match_method="test"),
            ConflictArticle(conflict_id=conflict.id, article_id=article_two.id, match_method="test"),
        ])
        db.add(Story(
            conflict_id=conflict.id, headline="AI draft", body_markdown="Evidence-led draft.",
            author_name="AI Editorial Engine", status="draft",
        ))
        db.add(WorkerHeartbeat(
            worker_name="rss-worker", last_seen_at=now, last_success_at=now, metrics={},
        ))
        db.commit()

        source_two.publisher = "Example Media"
        db.commit()
        same_publisher_result = operations.operations_status(db, now=now)
        assert same_publisher_result["readiness"]["checks"]["multi_publisher_conflict_available"] is False

        source_two.publisher = "Second Media"
        db.commit()
        result = operations.operations_status(db, now=now)
        assert result["readiness"]["status"] == "proven"
        assert result["readiness"]["article_generation_proven"] is True
        assert result["readiness"]["blockers"] == []
        assert result["readiness"]["ai_generated_drafts"] == 1
        assert result["readiness"]["last_ai_draft_at"] is not None
        assert result["readiness"]["checks"]["multi_publisher_conflict_available"] is True
    finally:
        db.close()
        engine.dispose()


def test_operations_status_explains_blockers_before_pipeline_can_run(monkeypatch):
    import app.operations as operations

    monkeypatch.setattr(operations, "provider_status", lambda: {
        "configured": False, "provider": None, "model": None, "message": "Configure AI provider.",
    })
    engine, db = make_session()
    try:
        result = operations.operations_status(db, now=datetime(2026, 12, 16, tzinfo=timezone.utc))
        assert result["readiness"]["status"] == "blocked"
        assert result["readiness"]["article_generation_proven"] is False
        assert "ai_provider_configured" in result["readiness"]["blockers"]
        assert "worker_online" in result["readiness"]["blockers"]
        assert "enabled_feeds_available" in result["readiness"]["blockers"]
        assert "news_articles_collected" in result["readiness"]["blockers"]
        assert "multi_publisher_conflict_available" in result["readiness"]["blockers"]
    finally:
        db.close()
        engine.dispose()
