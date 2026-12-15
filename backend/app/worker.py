import logging
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select

from app.api import refresh_source
from app.core.database import SessionLocal
from app.models import Source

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


def run() -> None:
    logger.info("RSS polling worker started; checking due feeds every 30 seconds")
    while True:
        try:
            poll_due_sources()
        except Exception:
            logger.exception("Polling cycle failed")
        time.sleep(30)


if __name__ == "__main__":
    run()
