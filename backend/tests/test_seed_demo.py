from datetime import datetime, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models import Conflict, Edition, Source, SourceArticle, Story
from app.seed_demo import DEMO_NOTICE, seed_demo_data


def test_demo_seed_populates_public_newspaper_and_is_idempotent():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    try:
        with Session(engine) as db:
            result = seed_demo_data(db)
            assert result == {
                "already_seeded": False, "sources": 3, "conflicts": 3,
                "articles": 9, "stories": 3, "editions": 2,
            }
            assert db.scalar(select(Source).where(Source.name == "DEMO — Civic Ledger")) is not None
            assert db.scalar(select(SourceArticle).where(SourceArticle.canonical_url.like("%demo.example.test%"))) is not None
            assert db.scalar(select(Story).where(Story.status == "published", Story.body_markdown.contains("DEMO SCENARIO"))) is not None
            editions = db.scalars(select(Edition).where(Edition.status == "published")).all()
            assert len(editions) == 2
            assert {item.edition_type for item in editions} == {"daily", "weekly"}
            assert all(item.content["articles_in_period"] > 0 for item in editions)
            assert all("DEMO EDITION" in item.summary for item in editions)
            again = seed_demo_data(db)
            assert again["already_seeded"] is True
            assert db.query(Conflict).count() == 3
            assert db.query(SourceArticle).count() == 9
            assert db.query(Story).filter(Story.status == "published").count() == 3
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_demo_seed_source_urls_use_reserved_example_domain():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    try:
        with Session(engine) as db:
            seed_demo_data(db)
            urls = [row[0] for row in db.execute(select(Source.feed_url)).all()]
            assert all("demo.example.test" in url for url in urls)
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
