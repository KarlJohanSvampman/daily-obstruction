import logging
import time
from datetime import date, datetime, timedelta, timezone
from time import perf_counter

from sqlalchemy import or_, select

from app.api import refresh_source
from app.core.database import SessionLocal
from app.editions import EDITION_TIMEZONE, edition_period, find_existing_edition, generate_edition_record
from app.models import Edition, Source, WorkerHeartbeat
from app.conflicts import auto_discover_conflicts
from app.investigation import process_queued_investigations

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
    metrics = {"sources_polled": 0, "provisional_conflicts_discovered": 0, "editions_generated": 0, "investigations_processed": 0}
    try:
        metrics["sources_polled"] = poll_due_sources()
        with SessionLocal() as db:
            metrics["provisional_conflicts_discovered"] = auto_discover_conflicts(db)
        metrics["editions_generated"] = generate_scheduled_editions()
        metrics["investigations_processed"] = process_queued_investigations()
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
