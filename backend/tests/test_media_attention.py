from datetime import date, datetime, timezone
from types import SimpleNamespace

from app.media_attention import build_daily_attention_snapshot


def test_daily_snapshot_separates_outlets_repetition_and_developments():
    day = date(2026, 12, 20)
    publisher_a = SimpleNamespace(name="A feed", publisher="Outlet A")
    publisher_b = SimpleNamespace(name="B feed", publisher="Outlet B")
    articles = [
        SimpleNamespace(published_at=datetime(2026, 12, 20, 8, tzinfo=timezone.utc), source=publisher_a, content_hash="a" * 64),
        SimpleNamespace(published_at=datetime(2026, 12, 20, 9, tzinfo=timezone.utc), source=publisher_b, content_hash="a" * 64),
        SimpleNamespace(published_at=datetime(2026, 12, 20, 10, tzinfo=timezone.utc), source=publisher_b, content_hash="b" * 64),
        SimpleNamespace(published_at=datetime(2026, 12, 19, 10, tzinfo=timezone.utc), source=publisher_a, content_hash="c" * 64),
        SimpleNamespace(published_at=None, source=publisher_a, content_hash=None),
    ]
    developments = [
        SimpleNamespace(occurred_at=datetime(2026, 12, 20, 11, tzinfo=timezone.utc), status="confirmed"),
        SimpleNamespace(occurred_at=datetime(2026, 12, 20, 12, tzinfo=timezone.utc), status="proposed"),
        SimpleNamespace(occurred_at=datetime(2026, 12, 20, 13, tzinfo=timezone.utc), status="rejected"),
    ]
    result = build_daily_attention_snapshot(9, articles, developments, day)
    assert result == {
        "conflict_id": 9,
        "snapshot_date": day,
        "article_count": 3,
        "unique_outlet_count": 2,
        "repeated_article_count": 1,
        "confirmed_development_count": 1,
        "proposed_development_count": 1,
    }


def test_daily_snapshot_handles_naive_timestamps_and_missing_hashes():
    result = build_daily_attention_snapshot(
        1,
        [SimpleNamespace(
            published_at=datetime(2026, 12, 20, 23, 0),
            source=SimpleNamespace(name="Outlet", publisher=None),
            content_hash=None,
        )],
        [],
        date(2026, 12, 20),
    )
    assert result["article_count"] == 1
    assert result["unique_outlet_count"] == 1
    assert result["repeated_article_count"] == 0
