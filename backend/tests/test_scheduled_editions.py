from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.worker import scheduled_edition_periods


STOCKHOLM = ZoneInfo("Europe/Stockholm")


def test_scheduled_editions_wait_until_six_local_time():
    before_six = datetime(2026, 12, 16, 4, 59, tzinfo=timezone.utc)
    assert scheduled_edition_periods(before_six) == []


def test_daily_catchup_uses_previous_seven_local_dates():
    after_six = datetime(2026, 12, 16, 6, 0, tzinfo=STOCKHOLM)
    periods = scheduled_edition_periods(after_six)
    daily = [period for kind, period in periods if kind == "daily"]
    assert daily == [
        datetime(2026, 12, 15).date(),
        datetime(2026, 12, 14).date(),
        datetime(2026, 12, 13).date(),
        datetime(2026, 12, 12).date(),
        datetime(2026, 12, 11).date(),
        datetime(2026, 12, 10).date(),
        datetime(2026, 12, 9).date(),
    ]


def test_weekly_schedule_targets_previous_monday():
    monday_after_six = datetime(2026, 12, 21, 6, 0, tzinfo=STOCKHOLM)
    periods = scheduled_edition_periods(monday_after_six)
    weekly = [period for kind, period in periods if kind == "weekly"]
    assert weekly == [datetime(2026, 12, 14).date()]


def test_weekly_period_remains_same_after_monday():
    wednesday = datetime(2026, 12, 23, 8, 0, tzinfo=STOCKHOLM)
    periods = scheduled_edition_periods(wednesday)
    weekly = [period for kind, period in periods if kind == "weekly"]
    assert weekly == [datetime(2026, 12, 14).date()]
