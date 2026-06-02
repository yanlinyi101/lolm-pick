from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_health_ok():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_seeded_session_has_data(session):
    from scraper.models import Hero
    assert session.query(Hero).count() == 4
