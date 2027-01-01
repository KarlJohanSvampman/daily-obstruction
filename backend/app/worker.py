import logging
import threading
import time
from datetime import date, datetime, timedelta, timezone
from time import perf_counter

from sqlalchemy import func, or_, select

from app.api import refresh_source
from app.core.database import SessionLocal
from app.editions import EDITION_TIMEZONE, edition_period, find_existing_edition, generate_edition_record
from app.models import Edition, Source, WorkerHeartbeat
from app.conflicts import auto_discover_conflicts
from app.conflict_developments import extract_conflict_developments
from app.media_attention import snapshot_daily_media_attention
from app.monitoring import queue_investigations_for_changes
from app.investigation import process_queued_investigations
from app.institutional_sources import refresh_institutional_sources
from app.core.config import settings
from app.models import Conflict, InstitutionalSourceSync, InvestigationJob, PublicationEditionProfile, SourceArticleChangeEvent

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("daily_obstruction.poller")


def poll_due_sources() -> int:
    """Refresh each enabled feed whose configured interval has elapsed."""
    now = datetime.now(timezone.utc)
    processed = 0
    with SessionLocal() as db:
        due = db.scalars(
            select(Source).where(
                Source.enabled.is_(True),
                or_(
                    Source.last_fetched_at.is_(None),
                    Source.last_fetched_at <= now - timedelta(minutes=1),
                ),
            ).order_by(Source.last_fetched_at.asc().nullsfirst()).limit(25)
        ).all()
        for source in due:
            if source.last_fetched_at and source.last_fetched_at > now - timedelta(minutes=source.polling_interval_minutes):
                continue
            try:
                result = refresh_source(source.id, db)
                processed += 1
                logger.info("Feed poll source_id=%s status=%s added=%s", source.id, result.status, result.added)
            except Exception:
                db.rollback()
                logger.exception("Feed poll failed for source_id=%s", source.id)
    return processed


def scheduled_edition_periods(now: datetime | None = None) -> list[tuple[str, date]]:
    """Return completed daily/weekly periods that are due in the configured local timezone."""
    local_now = (now or datetime.now(timezone.utc)).astimezone(EDITION_TIMEZONE)
    if local_now.hour < 6:
        return []
    periods = [
        ("daily", local_now.date() - timedelta(days=offset))
        for offset in range(1, 8)
    ]
    previous_week_monday = local_now.date() - timedelta(days=local_now.weekday() + 7)
    periods.append(("weekly", previous_week_monday))
    return periods


def generate_scheduled_editions(now: datetime | None = None) -> int:
    """Create missing scheduled snapshots; never overwrite existing or published editions."""
    generated = 0
    with SessionLocal() as db:
        for edition_type, period_date in scheduled_edition_periods(now):
            start, _ = edition_period(edition_type, period_date)
            existing = find_existing_edition(db, edition_type, start)
            if existing is not None:
                continue
            try:
                edition = generate_edition_record(db, edition_type, period_date)
                generated += 1
                logger.info(
                    "Scheduled %s edition generated id=%s period_start=%s",
                    edition_type, edition.id, edition.period_start.isoformat(),
                )
            except Exception:
                db.rollback()
                logger.exception(
                    "Scheduled %s edition failed for period_start=%s",
                    edition_type, period_date.isoformat(),
                )
    return generated


def refresh_due_institutional_sources(limit: int | None = None) -> int:
    """Refresh institutional pages for queued investigations and due active conflicts."""
    source_limit = limit if limit is not None else settings.institutional_source_fetches_per_cycle
    if source_limit <= 0:
        return 0
    now = datetime.now(timezone.utc)
    pairs: list[tuple[int, int]] = []
    with SessionLocal() as db:
        queued = db.execute(
            select(InvestigationJob.conflict_id, InvestigationJob.profile_id)
            .where(InvestigationJob.status == "queued", InvestigationJob.profile_id.is_not(None))
            .distinct().limit(10)
        ).all()
        pairs.extend((int(row[0]), int(row[1])) for row in queued)

        refresh_cutoff = now - timedelta(hours=max(1, settings.institutional_source_refresh_hours))
        due = db.execute(
            select(InstitutionalSourceSync.conflict_id, InstitutionalSourceSync.profile_id)
            .join(Conflict, Conflict.id == InstitutionalSourceSync.conflict_id)
            .join(PublicationEditionProfile, PublicationEditionProfile.id == InstitutionalSourceSync.profile_id)
            .where(
                Conflict.status != "closed",
                PublicationEditionProfile.enabled.is_(True),
                or_(InstitutionalSourceSync.last_success_at.is_(None),
                    InstitutionalSourceSync.last_success_at <= refresh_cutoff),
            )
            .distinct().limit(10)
        ).all()
        pairs.extend((int(row[0]), int(row[1])) for row in due)

        processed_pairs = set()
        attempted = 0
        for conflict_id, profile_id in pairs:
            pair = (conflict_id, profile_id)
            if pair in processed_pairs or attempted >= source_limit:
                continue
            processed_pairs.add(pair)
            try:
                result = refresh_institutional_sources(
                    db, conflict_id, profile_id, force=False,
                    max_sources=source_limit - attempted, now=now,
                )
                attempted += result["attempted"]
                if result["attempted"]:
                    logger.info(
                        "Institutional refresh conflict_id=%s profile_id=%s attempted=%s retrieved=%s unchanged=%s failed=%s",
                        conflict_id, profile_id, result["attempted"], result["retrieved"],
                        result["unchanged"], result["failed"],
                    )
            except Exception:
                db.rollback()
                logger.exception("Institutional refresh failed conflict_id=%s profile_id=%s", conflict_id, profile_id)
        return attempted


def touch_worker_heartbeat() -> None:
    """Refresh process liveness without overwriting the last completed cycle outcome."""
    with SessionLocal() as db:
        heartbeat = db.scalar(
            select(WorkerHeartbeat).where(WorkerHeartbeat.worker_name == "rss-worker")
        )
        now = datetime.now(timezone.utc)
        if heartbeat is None:
            heartbeat = WorkerHeartbeat(worker_name="rss-worker", last_seen_at=now)
            db.add(heartbeat)
        else:
            heartbeat.last_seen_at = now
        db.commit()


def record_worker_heartbeat(
    *,
    last_success: bool,
    cycle_duration_seconds: float,
    metrics: dict,
    error: str | None = None,
) -> None:
    """Persist the worker's latest liveness and cycle outcome for the operations view."""
    with SessionLocal() as db:
        heartbeat = db.scalar(
            select(WorkerHeartbeat).where(WorkerHeartbeat.worker_name == "rss-worker")
        )
        now = datetime.now(timezone.utc)
        if heartbeat is None:
            heartbeat = WorkerHeartbeat(worker_name="rss-worker", last_seen_at=now)
            db.add(heartbeat)
        heartbeat.last_seen_at = now
        if last_success:
            heartbeat.last_success_at = now
            heartbeat.last_error = None
        else:
            heartbeat.last_error = (error or "Worker cycle failed")[:4000]
        heartbeat.cycle_duration_seconds = round(cycle_duration_seconds, 3)
        heartbeat.metrics = metrics
        db.commit()


def run_once() -> dict:
    """Run one worker cycle and persist its result, making failures observable."""
    started = perf_counter()
    cycle_started_at = datetime.now(timezone.utc)
    metrics = {"sources_polled": 0, "article_updates_detected": 0, "change_investigations_queued": 0, "change_development_events_checked": 0, "change_developments_proposed": 0, "provisional_conflicts_discovered": 0, "developments_proposed": 0, "media_attention_snapshots_refreshed": 0, "editions_generated": 0, "investigations_processed": 0, "article_drafts_created": 0, "article_drafts_updated": 0, "article_drafts_not_updated": 0, "institutional_sources_refreshed": 0}
    heartbeat_stop = threading.Event()
    touch_worker_heartbeat()
    def keep_alive() -> None:
        while not heartbeat_stop.wait(30):
            try:
                touch_worker_heartbeat()
            except Exception:
                logger.exception("Could not refresh worker liveness heartbeat")
    heartbeat_thread = threading.Thread(target=keep_alive, name="worker-heartbeat", daemon=True)
    heartbeat_thread.start()
    try:
        metrics["sources_polled"] = poll_due_sources()
        with SessionLocal() as db:
            metrics["article_updates_detected"] = db.scalar(
                select(func.count()).select_from(SourceArticleChangeEvent).where(
                    SourceArticleChangeEvent.detected_at >= cycle_started_at
                )
            ) or 0
            change_result = queue_investigations_for_changes(db)
            metrics["change_investigations_queued"] = change_result["conflicts_queued"]
            from app.monitoring import extract_developments_for_changes
            development_result = extract_developments_for_changes(db)
            metrics["change_development_events_checked"] = development_result["events_checked"]
            metrics["change_developments_proposed"] = development_result["developments_proposed"]
            metrics["provisional_conflicts_discovered"] = auto_discover_conflicts(db)
            metrics["developments_proposed"] = extract_conflict_developments(db)
            metrics["media_attention_snapshots_refreshed"] = snapshot_daily_media_attention(db)
        metrics["editions_generated"] = generate_scheduled_editions()
        metrics["institutional_sources_refreshed"] = refresh_due_institutional_sources()
        metrics["investigations_processed"] = process_queued_investigations()
        # Report actual editorial output, not merely the number of AI jobs run.
        # This makes the news-to-article handoff observable in the dashboard.
        with SessionLocal() as db:
            completed_jobs = db.scalars(
                select(InvestigationJob).where(
                    InvestigationJob.status == "completed",
                    InvestigationJob.completed_at >= cycle_started_at,
                )
            ).all()
            for job in completed_jobs:
                generated = (job.result or {}).get("generated_article") or {}
                action = generated.get("action")
                if action == "created":
                    metrics["article_drafts_created"] += 1
                elif action == "updated":
                    metrics["article_drafts_updated"] += 1
                elif action == "not_updated":
                    metrics["article_drafts_not_updated"] += 1
        record_worker_heartbeat(
            last_success=True,
            cycle_duration_seconds=perf_counter() - started,
            metrics=metrics,
        )
    except Exception as exc:
        logger.exception("Worker cycle failed")
        record_worker_heartbeat(
            last_success=False,
            cycle_duration_seconds=perf_counter() - started,
            metrics=metrics,
            error=f"{type(exc).__name__}: {exc}",
        )
    finally:
        heartbeat_stop.set()
        heartbeat_thread.join(timeout=2)
    return metrics


def run() -> None:
    logger.info(
        "RSS, editions and investigation worker started; feed polling every 30 seconds; edition timezone=%s",
        EDITION_TIMEZONE,
    )
    while True:
        try:
            run_once()
        except Exception:
            # Keep the process alive even when the database is unavailable and
            # the heartbeat itself cannot be persisted; Docker can then restart
            # it only for genuine process exits, not transient DB outages.
            logger.exception("Worker cycle and heartbeat persistence failed")
        time.sleep(30)


if __name__ == "__main__":
    run()
