from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.conflicts import _coverage_for_conflict


def make_link(article_id, source_id, source_name, published_at):
    source = SimpleNamespace(name=source_name)
    article = SimpleNamespace(id=article_id, source_id=source_id, source=source, published_at=published_at)
    return SimpleNamespace(article=article)


def test_coverage_counts_articles_sources_and_daily_buckets():
    today = datetime.now(timezone.utc)
    conflict = SimpleNamespace(id=4, title="Ceasefire talks", status="active", article_links=[
        make_link(1, 1, "Outlet A", today - timedelta(days=1)),
        make_link(2, 1, "Outlet A", today - timedelta(days=1)),
        make_link(3, 2, "Outlet B", today),
        make_link(4, 3, "Outlet C", today - timedelta(days=40)),
        make_link(5, 3, "Outlet C", None),
    ])
    result = _coverage_for_conflict(conflict, 7)
    assert result["article_count"] == 3
    assert result["source_count"] == 2
    assert result["undated_article_count"] == 1
    assert sum(day["article_count"] for day in result["daily"]) == 3
    assert [source["source_name"] for source in result["sources"]] == ["Outlet A", "Outlet B"]


def test_coverage_handles_naive_publication_timestamps_as_utc():
    naive = datetime.now(timezone.utc).replace(tzinfo=None)
    conflict = SimpleNamespace(id=1, title="Test", status="active", article_links=[
        make_link(1, 1, "Outlet", naive),
    ])
    assert _coverage_for_conflict(conflict, 30)["article_count"] == 1
