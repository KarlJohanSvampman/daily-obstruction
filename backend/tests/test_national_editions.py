import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_multiple_national_publication_profiles_and_default(client):
    base = {"country_name":"Sweden","country_code":"SE","language_code":"sv-SE","title":"Dagens Obstruktion","slug":"sweden","timezone":"Europe/Stockholm","institution_sources":[{"name":"Statistics office","url":"https://stats.example.org","category":"statistics"}]}
    se = client.post("/publication-editions", json=base)
    assert se.status_code == 201 and se.json()["is_default"] is True
    no = {**base,"country_name":"Norway","country_code":"NO","language_code":"nb-NO","title":"Den daglige obstruksjonen","slug":"norway","timezone":"Europe/Oslo"}
    no["institution_sources"] = []
    assert client.post("/publication-editions", json=no).status_code == 201
    assert {x["country_code"] for x in client.get("/publication-editions").json()} == {"SE", "NO"}
    assert client.get("/publication-editions/default").json()["slug"] == "sweden"


def test_national_profile_rejects_non_http_institution_and_duplicate_slug(client):
    profile = {"country_name":"United Kingdom","country_code":"GB","language_code":"en-GB","title":"The Daily Obstruction","slug":"uk","institution_sources":[{"name":"Bad","url":"file:///etc/passwd"}]}
    assert client.post("/publication-editions", json=profile).status_code == 422
    profile["institution_sources"] = []
    assert client.post("/publication-editions", json=profile).status_code == 201
    assert client.post("/publication-editions", json=profile).status_code == 409
