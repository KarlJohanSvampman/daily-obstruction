from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models import Conflict, ConflictArticle, Source, SourceArticle
from app.conflicts import auto_discover_conflicts


def _db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return engine, factory()


def _add_source(db, name):
    source = Source(name=name, feed_url=f"https://{name.lower()}.example.org/rss", publisher=name,
                    language="en", enabled=True, polling_interval_minutes=30)
    db.add(source)
    db.flush()
    return source


def _add_article(db, source, title, index):
    article = SourceArticle(
        source_id=source.id, title=title,
        canonical_url=f"https://{source.name.lower()}.example.org/{index}",
        summary="Ceasefire negotiations and diplomatic talks continue between the parties.",
        filter_status="included", filter_reasons=[],
    )
    db.add(article)
    db.flush()
    return article


def test_auto_discovery_creates_review_candidates_and_links_articles(monkeypatch):
    engine, db = _db()
    queued = []
    monkeypatch.setattr("app.conflicts.enqueue_for_all_editions", lambda session, conflict_id: queued.append(conflict_id))
    try:
        first = _add_source(db, "OutletA")
        second = _add_source(db, "OutletB")
        a1 = _add_article(db, first, "Sudan army and RSF resume ceasefire negotiations", 1)
        a2 = _add_article(db, second, "Sudan RSF and army return to ceasefire talks", 2)
        db.commit()

        assert auto_discover_conflicts(db) == 1
        conflict = db.scalar(select(Conflict))
        links = db.scalars(select(ConflictArticle).where(ConflictArticle.conflict_id == conflict.id)).all()
        assert conflict.status == "review"
        assert len(links) == 2
        assert {link.match_method for link in links} == {"auto_candidate"}
        assert all(link.match_score is not None for link in links)
        assert queued == [conflict.id]

        # A second worker cycle must not create the same candidate again.
        assert auto_discover_conflicts(db) == 0
        assert len(db.scalars(select(Conflict)).all()) == 1
    finally:
        db.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_auto_discovery_requires_independent_publishers(monkeypatch):
    engine, db = _db()
    monkeypatch.setattr("app.conflicts.enqueue_for_all_editions", lambda *args: None)
    try:
        source = _add_source(db, "OneOutlet")
        _add_article(db, source, "Gaza Israel ceasefire talks continue", 1)
        _add_article(db, source, "Israel Gaza ceasefire negotiations resume", 2)
        db.commit()
        assert auto_discover_conflicts(db) == 0
        assert db.scalars(select(Conflict)).all() == []
    finally:
        db.close()
        Base.metadata.drop_all(engine)
        engine.dispose()
