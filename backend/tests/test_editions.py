from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.editions import edition_period

STOCKHOLM = ZoneInfo("Europe/Stockholm")


def test_daily_edition_period_uses_local_calendar_day():
    start, end = edition_period("daily", date(2026, 12, 15))
    assert start == datetime(2026, 12, 15, tzinfo=STOCKHOLM)
    assert end == datetime(2026, 12, 16, tzinfo=STOCKHOLM)
    assert end.astimezone(timezone.utc) - start.astimezone(timezone.utc) == timedelta(days=1)


def test_weekly_edition_period_normalizes_to_local_monday():
    start, end = edition_period("weekly", date(2026, 12, 17))
    assert start == datetime(2026, 12, 14, tzinfo=STOCKHOLM)
    assert end == datetime(2026, 12, 21, tzinfo=STOCKHOLM)
    assert end.astimezone(timezone.utc) - start.astimezone(timezone.utc) == timedelta(days=7)


def test_daily_edition_period_handles_spring_dst_transition():
    start, end = edition_period("daily", date(2026, 3, 29))
    assert start == datetime(2026, 3, 29, tzinfo=STOCKHOLM)
    assert end == datetime(2026, 3, 30, tzinfo=STOCKHOLM)
    assert end.astimezone(timezone.utc) - start.astimezone(timezone.utc) == timedelta(hours=23)


def test_daily_edition_period_handles_autumn_dst_transition():
    start, end = edition_period("daily", date(2026, 10, 25))
    assert start == datetime(2026, 10, 25, tzinfo=STOCKHOLM)
    assert end == datetime(2026, 10, 26, tzinfo=STOCKHOLM)
    assert end.astimezone(timezone.utc) - start.astimezone(timezone.utc) == timedelta(hours=25)


def test_invalid_edition_type_is_rejected():
    import pytest
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        edition_period("monthly", date(2026, 12, 15))
    assert exc.value.status_code == 422
