def test_health_ok(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_seeded_session_has_data(session):
    from scraper.models import Hero
    assert session.query(Hero).count() == 4


def test_heroes_endpoint(client):
    resp = client.get("/heroes")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 4
    assert body[0]["hero_id"] == "10001"
