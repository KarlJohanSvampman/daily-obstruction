from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models import Conflict, PublicationEditionProfile
from app.institutional_sources import extract_text, validate_public_https_url


def test_extract_text_omits_script_and_style_content():
    source = b"<html><head><style>hidden css</style><script>secret()</script></head><body><h1>Official report</h1><p>Public findings and statistics.</p></body></html>"
    result = extract_text(source, "text/html")
    assert "Official report" in result
    assert "Public findings" in result
    assert "hidden css" not in result
    assert "secret()" not in result


def test_only_https_is_accepted():
    import pytest
    with pytest.raises(ValueError, match="HTTPS"):
        validate_public_https_url("http://example.org/data")


def test_retrieve_endpoint_persists_provenance_and_queues_updated_analysis(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    queued = []
    monkeypatch.setattr("app.institutional_sources.fetch_official_source", lambda url: {
        "host": "stats.example.org", "content_type": "text/html", "http_status": 200,
        "content": "Official population figures and methodology details. " * 5,
        "content_hash": "a" * 64, "retrieved_at": datetime.now(timezone.utc),
    })
    monkeypatch.setattr("app.institutional_sources.enqueue_for_all_editions", lambda db, conflict_id: queued.append(conflict_id))
    with TestingSession() as db:
        conflict = Conflict(title="Public spending dispute")
        profile = PublicationEditionProfile(
            country_code="SE", country_name="Sweden", language_code="sv-SE",
            title="Edition", slug="test-edition", timezone="Europe/Stockholm",
            institution_sources=[{"name": "Statistics Office", "url": "https://stats.example.org/report", "category": "statistics"}],
            enabled=True,
        )
        db.add_all([conflict, profile])
        db.commit()
        ids = conflict.id, profile.id
    try:
        with TestClient(app) as client:
            response = client.post(f"/conflicts/{ids[0]}/research/retrieve?profile_id={ids[1]}")
        assert response.status_code == 200
        payload = response.json()
        assert payload["retrieved"] == 1
        assert payload["failed"] == 0
        with TestingSession() as db:
            from app.models import ResearchEvidence
            evidence = db.query(ResearchEvidence).one()
            assert evidence.source_title == "Statistics Office"
            assert evidence.content_hash == "a" * 64
            assert evidence.retrieved_at is not None
            assert evidence.source_content.startswith("Official population")
        assert queued == [ids[0]]
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()



def test_refresh_is_freshness_aware_and_avoids_duplicate_evidence(monkeypatch):
    from datetime import timedelta
    from app.institutional_sources import refresh_institutional_sources
    from app.models import InstitutionalSourceSync, ResearchEvidence

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    now = datetime.now(timezone.utc)
    with TestingSession() as db:
        conflict = Conflict(title="Water allocation dispute")
        profile = PublicationEditionProfile(
            country_code="SE", country_name="Sweden", language_code="sv-SE",
            title="Edition", slug="sync-edition", timezone="Europe/Stockholm",
            institution_sources=[{"name":"Statistics Office","url":"https://stats.example.org/report"}],
            enabled=True,
        )
        db.add_all([conflict, profile])
        db.commit()
        ids = conflict.id, profile.id

    fetched_calls = []
    monkeypatch.setattr("app.institutional_sources.fetch_official_source", lambda url: (
        fetched_calls.append(url) or {
            "content":"Official figures and methodology details. " * 4,
            "content_hash":"b" * 64,"content_type":"text/html","http_status":200,
            "retrieved_at":now,
        }
    ))
    monkeypatch.setattr("app.institutional_sources.enqueue_for_all_editions", lambda db, conflict_id: [])
    try:
        with TestingSession() as db:
            first = refresh_institutional_sources(db, *ids, now=now)
            assert first["retrieved"] == 1
            second = refresh_institutional_sources(db, *ids, now=now + timedelta(hours=1))
            assert second["attempted"] == 0
            assert second["fresh"] == 1
            assert len(fetched_calls) == 1
            assert db.query(ResearchEvidence).count() == 1
            sync = db.query(InstitutionalSourceSync).one()
            assert sync.last_success_at is not None
            assert sync.last_content_hash == "b" * 64
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_refresh_failure_uses_retry_backoff(monkeypatch):
    from datetime import timedelta
    from app.institutional_sources import refresh_institutional_sources
    from app.models import InstitutionalSourceSync

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    now = datetime.now(timezone.utc)
    with TestingSession() as db:
        conflict = Conflict(title="Transit funding dispute")
        profile = PublicationEditionProfile(
            country_code="NO", country_name="Norway", language_code="no",
            title="Edition", slug="sync-norway", timezone="Europe/Oslo",
            institution_sources=[{"name":"Statistics Office","url":"https://stats.example.org/report"}],
            enabled=True,
        )
        db.add_all([conflict, profile])
        db.commit()
        ids = conflict.id, profile.id

    calls = []
    def fail(url):
        calls.append(url)
        raise ValueError("temporary network error")
    monkeypatch.setattr("app.institutional_sources.fetch_official_source", fail)
    try:
        with TestingSession() as db:
            first = refresh_institutional_sources(db, *ids, now=now)
            second = refresh_institutional_sources(db, *ids, now=now + timedelta(hours=1))
            assert first["failed"] == 1
            assert second["backoff"] == 1
            assert len(calls) == 1
            sync = db.query(InstitutionalSourceSync).one()
            assert "temporary network error" in sync.last_error
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()



def test_refresh_can_target_only_named_institutions(monkeypatch):
    from app.institutional_sources import refresh_institutional_sources
    from app.models import InstitutionalSourceSync, ResearchEvidence

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    now = datetime.now(timezone.utc)
    with TestingSession() as db:
        conflict = Conflict(title="Water allocation dispute")
        profile = PublicationEditionProfile(
            country_code="SE", country_name="Sweden", language_code="sv-SE",
            title="Edition", slug="targeted-edition", timezone="Europe/Stockholm",
            institution_sources=[
                {"name": "Statistics Office", "url": "https://stats.example.org/report"},
                {"name": "Environment Agency", "url": "https://environment.example.org/water"},
            ],
            enabled=True,
        )
        db.add_all([conflict, profile])
        db.commit()
        ids = conflict.id, profile.id

    fetched_calls = []
    monkeypatch.setattr("app.institutional_sources.fetch_official_source", lambda url: (
        fetched_calls.append(url) or {
            "content": "Official water figures and methodology details. " * 4,
            "content_hash": ("c" if "stats." in url else "d") * 64,
            "content_type": "text/html", "http_status": 200, "retrieved_at": now,
        }
    ))
    monkeypatch.setattr("app.institutional_sources.enqueue_for_all_editions", lambda db, conflict_id: [])
    try:
        with TestingSession() as db:
            result = refresh_institutional_sources(
                db, *ids, now=now, institution_names=["statistics office", "Not Configured"],
            )
            assert result["retrieved"] == 1
            assert result["requested_institutions"] == ["not configured", "statistics office"]
            assert result["unmatched_institutions"] == ["not configured"]
            assert fetched_calls == ["https://stats.example.org/report"]
            assert db.query(ResearchEvidence).count() == 1
            assert db.query(InstitutionalSourceSync).count() == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
