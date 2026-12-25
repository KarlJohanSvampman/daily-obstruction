from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models import Conflict, ConflictArticle, Source, SourceArticle, SourceArticleChangeEvent


def _entry(title, summary, author="Reporter", link="https://publisher.test/story"):
    return {"title": title, "summary": summary, "link": link, "author": author,
            "published_parsed": None, "updated_parsed": None}


def _client_and_factory():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return engine, factory


class _Response:
    content = b"<rss/>"
    def raise_for_status(self):
        return None


class _Client:
    def __init__(self, **kwargs):
        pass
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def get(self, url):
        return _Response()


def test_refresh_records_content_revision_and_exposes_it_to_monitoring_api():
    engine, factory = _client_and_factory()
    try:
        with factory() as db:
            source = Source(name="Publisher", feed_url="https://publisher.test/feed.xml",
                            publisher="Publisher", enabled=True)
            db.add(source)
            db.flush()
            article = SourceArticle(
                source_id=source.id, title="Original headline",
                canonical_url="https://publisher.test/story",
                summary="The original short summary.", author="Reporter",
                published_at=None,
                content_hash="a" * 64, filter_status="included", filter_reasons=[],
            )
            db.add(article)
            db.flush()
            conflict = Conflict(title="Tracked issue")
            db.add(conflict)
            db.flush()
            db.add(ConflictArticle(conflict_id=conflict.id, article_id=article.id))
            db.commit()
            source_id, article_id, conflict_id = source.id, article.id, conflict.id

        parsed = SimpleNamespace(bozo=False, entries=[
            _entry("Updated headline", "A materially expanded account with new details.")
        ])
        with patch("app.api._assert_public_feed_url"), patch("app.api.httpx.Client", _Client), patch("app.api.feedparser.parse", return_value=parsed):
            with TestClient(app) as client:
                response = client.post(f"/sources/{source_id}/refresh")
                assert response.status_code == 200
                assert response.json()["added"] == 0
                assert response.json()["updated"] == 1
                payload = client.get(f"/monitoring/changes?conflict_id={conflict_id}").json()
                assert payload["count"] == 1
                event = payload["changes"][0]
                assert event["change_type"] == "content_updated"
                assert event["changed_fields"] == ["title", "summary"]
                assert event["before"]["title"] == "Original headline"
                assert event["after"]["title"] == "Updated headline"
                assert event["article"]["id"] == article_id
                assert event["conflict_ids"] == [conflict_id]
                assert event["investigation_checked_at"] is None
                assert event["investigation_conflict_ids"] == []
                assert event["development_checked_at"] is None
                assert event["development_conflict_ids"] == []

        with factory() as db:
            assert db.get(SourceArticle, article_id).title == "Updated headline"
            assert len(db.scalars(select(SourceArticleChangeEvent)).all()) == 1
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_metadata_only_revision_is_distinguished_and_unchanged_poll_is_ignored():
    engine, factory = _client_and_factory()
    try:
        with factory() as db:
            source = Source(name="Publisher", feed_url="https://publisher.test/feed.xml",
                            publisher="Publisher")
            db.add(source)
            db.flush()
            db.add(SourceArticle(
                source_id=source.id, title="Stable headline",
                canonical_url="https://publisher.test/story", summary="Same summary.",
                author=None, content_hash="b" * 64,
                filter_status="included", filter_reasons=[],
            ))
            db.commit()
            source_id = source.id

        parsed = SimpleNamespace(bozo=False, entries=[_entry("Stable headline", "Same summary.")])
        with patch("app.api._assert_public_feed_url"), patch("app.api.httpx.Client", _Client), patch("app.api.feedparser.parse", return_value=parsed):
            with TestClient(app) as client:
                first = client.post(f"/sources/{source_id}/refresh")
                assert first.json()["updated"] == 1
                assert first.json()["added"] == 0
                second = client.post(f"/sources/{source_id}/refresh")
                assert second.json()["updated"] == 0
                assert second.json()["skipped"] == 1
                payload = client.get("/monitoring/changes").json()
                assert payload["count"] == 1
                assert payload["changes"][0]["change_type"] == "metadata_updated"
                assert payload["changes"][0]["changed_fields"] == ["author"]
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()



def test_content_revision_queues_fresh_investigation_for_linked_active_conflict_once():
    from app.monitoring import queue_investigations_for_changes
    from app.models import InvestigationJob

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    try:
        with factory() as db:
            source = Source(name="Publisher", feed_url="https://publisher.test/feed.xml", publisher="Publisher")
            db.add(source)
            db.flush()
            article = SourceArticle(
                source_id=source.id, title="Revised headline",
                canonical_url="https://publisher.test/story",
                summary="The revised report adds a significant new detail.",
                content_hash="c" * 64, filter_status="included", filter_reasons=[],
            )
            conflict = Conflict(title="Tracked policy dispute", status="active")
            db.add_all([article, conflict])
            db.flush()
            db.add(ConflictArticle(conflict_id=conflict.id, article_id=article.id))
            event = SourceArticleChangeEvent(
                source_article_id=article.id, source_id=source.id,
                change_type="content_updated", changed_fields=["summary"],
                before={"summary": "Old summary."},
                after={"summary": article.summary},
                previous_hash="b" * 64, current_hash="c" * 64,
            )
            db.add(event)
            db.commit()
            event_id = event.id

            result = queue_investigations_for_changes(db)
            assert result == {"events_checked": 1, "conflicts_queued": 1}
            jobs = db.scalars(select(InvestigationJob).where(
                InvestigationJob.conflict_id == conflict.id,
            )).all()
            assert len(jobs) == 1
            assert jobs[0].status == "queued"
            assert jobs[0].input_snapshot["articles"][0]["summary"] == article.summary

            second = queue_investigations_for_changes(db)
            assert second == {"events_checked": 0, "conflicts_queued": 0}
            assert db.scalars(select(InvestigationJob)).all().__len__() == 1
            checked_event = db.get(SourceArticleChangeEvent, event_id)
            assert checked_event.investigation_conflict_ids == [conflict.id]
            assert checked_event.investigation_checked_at is not None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_metadata_correction_does_not_trigger_investigation():
    from app.monitoring import queue_investigations_for_changes

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    try:
        with factory() as db:
            source = Source(name="Publisher", feed_url="https://publisher.test/feed.xml")
            db.add(source)
            db.flush()
            article = SourceArticle(
                source_id=source.id, title="Headline",
                canonical_url="https://publisher.test/story",
                filter_status="included", filter_reasons=[],
            )
            db.add(article)
            db.flush()
            conflict = Conflict(title="Tracked issue", status="active")
            db.add(conflict)
            db.flush()
            db.add(ConflictArticle(conflict_id=conflict.id, article_id=article.id))
            db.add(SourceArticleChangeEvent(
                source_article_id=article.id, source_id=source.id,
                change_type="metadata_updated", changed_fields=["author"],
                before={"author": None}, after={"author": "Reporter"},
            ))
            db.commit()
            result = queue_investigations_for_changes(db)
            assert result == {"events_checked": 0, "conflicts_queued": 0}
            from app.models import InvestigationJob
            assert db.scalars(select(InvestigationJob)).all() == []
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()



def test_material_change_runs_targeted_development_extraction_even_when_article_already_linked():
    from app.monitoring import extract_developments_for_changes
    from app.models import ConflictDevelopment, DevelopmentArticle

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    try:
        with factory() as db:
            source = Source(name="Publisher", feed_url="https://publisher.test/feed.xml", publisher="Publisher")
            db.add(source)
            db.flush()
            article = SourceArticle(
                source_id=source.id, title="Updated report: parliament approves the measure",
                canonical_url="https://publisher.test/story",
                summary="The revised report now describes a separate vote approving implementation.",
                content_hash="d" * 64, filter_status="included", filter_reasons=[],
            )
            conflict = Conflict(title="Tracked policy dispute", status="active")
            db.add_all([article, conflict])
            db.flush()
            db.add(ConflictArticle(conflict_id=conflict.id, article_id=article.id))
            existing = ConflictDevelopment(
                conflict_id=conflict.id, title="Committee debates the proposal",
                summary="The committee held an earlier debate on the proposal.",
                development_type="event", status="proposed", confidence=0.9,
            )
            db.add(existing)
            db.flush()
            db.add(DevelopmentArticle(development_id=existing.id, article_id=article.id))
            event = SourceArticleChangeEvent(
                source_article_id=article.id, source_id=source.id,
                change_type="content_updated", changed_fields=["summary"],
                before={"summary": "The original report only described the proposal."},
                after={"summary": article.summary},
                previous_hash="c" * 64, current_hash="d" * 64,
            )
            db.add(event)
            db.commit()
            event_id, conflict_id, article_id = event.id, conflict.id, article.id

            def provider(snapshot):
                assert snapshot["new_articles"][0]["id"] == article_id
                assert snapshot["new_articles"][0]["summary"] == (
                    "The revised report now describes a separate vote approving implementation."
                )
                return {"developments": [{
                    "title": "Parliament approves implementation",
                    "summary": "Parliament voted to approve the measure, moving it from proposal to implementation.",
                    "development_type": "decision",
                    "occurred_at": "2026-12-25T10:00:00Z",
                    "article_ids": [article_id],
                    "confidence": 0.94,
                }]}

            result = extract_developments_for_changes(db, provider=provider)
            assert result == {"events_checked": 1, "conflicts_processed": 1, "developments_proposed": 1}
            items = db.scalars(select(ConflictDevelopment).where(
                ConflictDevelopment.conflict_id == conflict_id,
            )).all()
            assert len(items) == 2
            assert all(item.status == "proposed" for item in items)
            assert db.get(SourceArticleChangeEvent, event_id).development_checked_at is not None
            assert db.get(SourceArticleChangeEvent, event_id).development_conflict_ids == [conflict_id]
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_failed_change_development_extraction_remains_retryable():
    from app.monitoring import extract_developments_for_changes

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    try:
        with factory() as db:
            source = Source(name="Publisher", feed_url="https://publisher.test/feed.xml")
            db.add(source)
            db.flush()
            article = SourceArticle(
                source_id=source.id, title="Revised headline",
                canonical_url="https://publisher.test/story", summary="Updated report with new facts.",
            )
            conflict = Conflict(title="Tracked issue", status="active")
            db.add_all([article, conflict])
            db.flush()
            db.add(ConflictArticle(conflict_id=conflict.id, article_id=article.id))
            event = SourceArticleChangeEvent(
                source_article_id=article.id, source_id=source.id,
                change_type="content_updated", changed_fields=["summary"],
                before={"summary": "Old summary."}, after={"summary": article.summary},
            )
            db.add(event)
            db.commit()
            event_id = event.id

            def broken_provider(snapshot):
                raise RuntimeError("temporary provider failure")

            try:
                extract_developments_for_changes(db, provider=broken_provider)
            except RuntimeError:
                pass
            else:
                raise AssertionError("provider failure should remain visible to the worker")
            assert db.get(SourceArticleChangeEvent, event_id).development_checked_at is None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
