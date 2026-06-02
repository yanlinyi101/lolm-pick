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


def test_recommend_endpoint_returns_counters(client):
    resp = client.post("/picks/recommend", json={"enemy_heroes": ["10001"], "role": 5, "tier": 1})
    assert resp.status_code == 200
    body = resp.json()
    ids = [r["hero_id"] for r in body["recommendations"]]
    assert set(ids) == {"10049", "10059", "10016"}
    assert body["push_sent"] is False


def test_recommend_endpoint_validates_role_range(client):
    resp = client.post("/picks/recommend", json={"enemy_heroes": ["10001"], "role": 9})
    assert resp.status_code == 422  # role must be 1-5


def test_recommend_endpoint_empty_enemies_ok(client):
    resp = client.post("/picks/recommend", json={"enemy_heroes": [], "role": 5})
    assert resp.status_code == 200
    for r in resp.json()["recommendations"]:
        assert abs(r["counter_score"] - 0.5) < 1e-6


def test_recommend_endpoint_push_false_without_apns(client):
    resp = client.post(
        "/picks/recommend",
        json={"enemy_heroes": ["10001"], "role": 5, "tier": 1, "device_token": "devicetoken123"},
    )
    assert resp.status_code == 200
    assert resp.json()["push_sent"] is False
    assert len(resp.json()["recommendations"]) == 3


def test_init_schema_creates_queryable_empty_tables():
    from scraper.db import make_engine, make_session_factory
    from scraper.models import Hero
    import backend.db as bdb

    # Point the module engine at a fresh empty in-memory DB and init the schema.
    engine = make_engine("sqlite+pysqlite:///:memory:")
    original = bdb._engine
    bdb._engine = engine
    try:
        bdb.init_schema()
        sess = make_session_factory(engine)()
        # Schema exists; table is queryable and empty (no ProgrammingError).
        assert sess.query(Hero).count() == 0
        sess.close()
    finally:
        bdb._engine = original
