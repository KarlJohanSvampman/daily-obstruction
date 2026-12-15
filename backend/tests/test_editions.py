from datetime import date, datetime, timezone

from app.editions import edition_period


def test_daily_edition_period_is_one_utc_day():
    start, end = edition_period("daily", date(2026, 12, 15))
    assert start == datetime(2026, 12, 15, tzinfo=timezone.utc)
    assert (end - start).days == 1


def test_weekly_edition_period_normalizes_to_monday():
    start, end = edition_period("weekly", date(2026, 12, 17))
    assert start == datetime(2026, 12, 14, tzinfo=timezone.utc)
    assert (end - start).days == 7


def test_invalid_edition_type_is_rejected():
    import pytest
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        edition_period("monthly", date(2026, 12, 15))
    assert exc.value.status_code == 422
