from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models import WorkerHeartbeat
from app import worker


def test_touch_worker_heartbeat_updates_liveness_without_rewriting_cycle_result(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    now = datetime.now(timezone.utc)
    prior_success = now - timedelta(hours=2)
    prior_seen = now - timedelta(minutes=5)
    with Session(engine) as db:
        db.add(WorkerHeartbeat(
            worker_name="rss-worker",
            last_seen_at=prior_seen,
            last_success_at=prior_success,
            last_error="previous cycle error",
            metrics={"article_drafts_created": 2},
        ))
        db.commit()

    monkeypatch.setattr(worker, "SessionLocal", lambda: Session(engine))
    try:
        worker.touch_worker_heartbeat()
        with Session(engine) as db:
            heartbeat = db.scalar(
                select(WorkerHeartbeat).where(WorkerHeartbeat.worker_name == "rss-worker")
            )
            assert heartbeat.last_seen_at.replace(tzinfo=timezone.utc) > prior_seen
            assert heartbeat.last_success_at.replace(tzinfo=timezone.utc) == prior_success
            assert heartbeat.last_error == "previous cycle error"
            assert heartbeat.metrics == {"article_drafts_created": 2}
    finally:
        engine.dispose()


def test_touch_worker_heartbeat_creates_missing_record(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(worker, "SessionLocal", lambda: Session(engine))
    try:
        worker.touch_worker_heartbeat()
        with Session(engine) as db:
            heartbeat = db.scalar(
                select(WorkerHeartbeat).where(WorkerHeartbeat.worker_name == "rss-worker")
            )
            assert heartbeat is not None
            assert heartbeat.last_seen_at is not None
    finally:
        engine.dispose()
