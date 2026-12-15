import logging
import time
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import or_, select

from app.api import refresh_source
from app.core.database import SessionLocal
from app.editions import EDITION_TIMEZONE, edition_period, generate_edition_record
from app.models import Edition, Source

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
            existing = db.scalar(select(Edition.id).where(
                Edition.edition_type == edition_type,
                Edition.period_start == start,
            ))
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


def run() -> None:
    logger.info(
        "RSS and editions worker started; feed polling every 30 seconds; edition timezone=%s",
        EDITION_TIMEZONE,
    )
    while True:
        try:
            poll_due_sources()
            generate_scheduled_editions()
        except Exception:
            logger.exception("Worker cycle failed")
        time.sleep(30)


if __name__ == "__main__":
    run()
