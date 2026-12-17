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
