from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models import Conflict, ConflictArticle, Source, SourceArticle, Story, StorySource, WorkerHeartbeat
from app.pipeline_diagnostic import build_pipeline_diagnostic


def make_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    return engine, Session(engine)


def test_diagnostic_requires_a_traceable_ai_draft_linked_to_two_publishers(monkeypatch):
    import app.pipeline_diagnostic as diagnostic

    monkeypatch.setattr(diagnostic, "provider_status", lambda: {"configured": True})
    engine, db = make_session()
    try:
        now = datetime(2026, 12, 29, 12, tzinfo=timezone.utc)
        first = Source(name="First outlet", publisher="First Media", feed_url="https://first.test/rss",
                       enabled=True, last_success_at=now)
        second = Source(name="Second outlet", publisher="Second Media", feed_url="https://second.test/rss",
                        enabled=True, last_success_at=now)
        conflict = Conflict(title="River allocation dispute", description="A contested allocation decision.",
                            status="active")
        db.add_all([first, second, conflict])
        db.flush()
        article_one = SourceArticle(source_id=first.id, title="Council river plan",
                                    canonical_url="https://first.test/story")
        article_two = SourceArticle(source_id=second.id, title="Residents challenge river plan",
                                    canonical_url="https://second.test/story")
        db.add_all([article_one, article_two])
        db.flush()
        db.add_all([
            ConflictArticle(conflict_id=conflict.id, article_id=article_one.id, match_method="test"),
            ConflictArticle(conflict_id=conflict.id, article_id=article_two.id, match_method="test"),
        ])
        story = Story(conflict_id=conflict.id, headline="AI draft", body_markdown="Evidence-led draft.",
                      author_name="AI Editorial Engine", status="draft")
        db.add(story)
        db.flush()
        db.add_all([
            StorySource(story_id=story.id, source_article_id=article_one.id,
                        source_label="First outlet", source_url=article_one.canonical_url),
            StorySource(story_id=story.id, source_article_id=article_two.id,
                        source_label="Second outlet", source_url=article_two.canonical_url),
            WorkerHeartbeat(worker_name="rss-worker", last_seen_at=now, last_success_at=now, metrics={}),
        ])
        db.commit()

        report = build_pipeline_diagnostic(db, now=now)
        assert report["status"] == "verified_sourced_draft_exists"
        assert report["sourced_ai_drafts_for_active_conflicts_with_two_publishers"] == 1
        assert report["blockers"] == []

        second.publisher = "First Media"
        # Publisher identity is derived from the article's registrable domain,
        # so model the same publisher with a second URL on the first domain.
        article_two.canonical_url = "https://first.test/another-story"
        db.commit()
        report = build_pipeline_diagnostic(db, now=now)
        assert report["status"] == "not_yet_verified"
        assert report["checks"]["sourced_ai_draft_from_multiple_publishers"] is False
        assert "sourced_ai_draft_from_multiple_publishers" in report["blockers"]

        second.publisher = "Second Media"
        conflict.status = "closed"
        db.commit()
        report = build_pipeline_diagnostic(db, now=now)
        assert report["status"] == "not_yet_verified"
        assert report["checks"]["sourced_ai_draft_from_multiple_publishers"] is False
    finally:
        db.close()
        engine.dispose()


def test_diagnostic_does_not_claim_verification_without_worker_or_feed_success(monkeypatch):
    import app.pipeline_diagnostic as diagnostic

    monkeypatch.setattr(diagnostic, "provider_status", lambda: {"configured": False})
    engine, db = make_session()
    try:
        report = build_pipeline_diagnostic(db, now=datetime(2026, 12, 29, 12, tzinfo=timezone.utc))
        assert report["status"] == "not_yet_verified"
        assert report["checks"]["worker_online"] is False
        assert report["checks"]["at_least_one_feed_fetched_recently"] is False
        assert report["safety"].startswith("Read-only")
    finally:
        db.close()
        engine.dispose()



def test_old_feed_success_does_not_count_as_recent_pipeline_activity(monkeypatch):
    import app.pipeline_diagnostic as diagnostic

    monkeypatch.setattr(diagnostic, "provider_status", lambda: {"configured": True})
    engine, db = make_session()
    try:
        now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        db.add(Source(
            name="Stale outlet", publisher="Stale Media", feed_url="https://stale.test/rss",
            enabled=True, polling_interval_minutes=30,
            last_success_at=datetime(2026, 12, 30, 8, tzinfo=timezone.utc),
        ))
        db.add(WorkerHeartbeat(
            worker_name="rss-worker", last_seen_at=now, last_success_at=now, metrics={},
        ))
        db.commit()

        report = build_pipeline_diagnostic(db, now=now)
        assert report["feeds"]["successful_at_least_once"] == 1
        assert report["feeds"]["successful_recently"] == 0
        assert report["checks"]["at_least_one_feed_fetched_recently"] is False
        assert "at_least_one_feed_fetched_recently" in report["blockers"]
    finally:
        db.close()
        engine.dispose()



def test_source_independence_rejects_duplicate_article_and_feed_category_labels():
    from app.source_independence import independent_source_counts

    rows = [
        ("https://www.nytimes.com/2026/12/17/science/chimp-pacemaker.html?utm_source=rss", "The New York Times: Science", "NYT Science"),
        ("https://nytimes.com/2026/12/17/science/chimp-pacemaker.html#comments", "The New York Times: World", "NYT World"),
    ]
    assert independent_source_counts(rows) == (1, 1)


def test_source_independence_uses_publisher_domain_not_feed_category():
    from app.source_independence import independent_source_counts

    rows = [
        ("https://www.nytimes.com/politics/story-a", "The New York Times: Politics", "NYT Politics"),
        ("https://www.nytimes.com/world/story-b", "The New York Times: World", "NYT World"),
    ]
    assert independent_source_counts(rows) == (2, 1)


def test_source_independence_accepts_distinct_publishers_and_articles():
    from app.source_independence import independent_source_counts

    rows = [
        ("https://www.bbc.co.uk/news/story-a?utm_campaign=rss", "BBC News: UK", "BBC UK"),
        ("https://www.theguardian.com/world/story-b", "The Guardian", "Guardian"),
    ]
    assert independent_source_counts(rows) == (2, 2)


def test_source_independence_normalizes_tracking_and_default_ports():
    from app.source_independence import normalized_article_url

    assert normalized_article_url("https://www.example.com/story/?utm_source=rss&ref=home#top") == "https://example.com/story?ref=home"
    assert normalized_article_url("https://example.com:443/story") == "https://example.com/story"
