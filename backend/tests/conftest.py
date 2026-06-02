from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from scraper.db import init_db, make_session_factory
from scraper.models import CounterMatchup, Hero, HeroStat
from backend.db import get_session
from backend.main import app


def _seed(session):
    heroes = [
        Hero(hero_id="10001", name_zh="盖伦", title="德玛西亚之力", alias="gailun",
             roles=["战士"], lanes=["单人路"], avatar_url="http://x/garen.png", wildrift_slug="garen"),
        Hero(hero_id="10049", name_zh="希瓦娜", title="半龙少女", alias="xiwana",
             roles=["战士"], lanes=["打野"], avatar_url="http://x/shyvana.png", wildrift_slug="shyvana"),
        Hero(hero_id="10059", name_zh="李青", title="盲僧", alias="liqing",
             roles=["刺客"], lanes=["打野"], avatar_url="http://x/leesin.png", wildrift_slug="lee-sin"),
        Hero(hero_id="10016", name_zh="赵信", title="德邦总管", alias="zhaoxin",
             roles=["战士"], lanes=["打野"], avatar_url="http://x/xinzhao.png", wildrift_slug="xin-zhao"),
    ]
    session.add_all(heroes)
    session.add_all([
        CounterMatchup(hero_id="10001", counter_id="10049", win_rate=0.6103, sample_size=195, updated_at=datetime(2026, 6, 1)),
        CounterMatchup(hero_id="10001", counter_id="10059", win_rate=0.6077, sample_size=130, updated_at=datetime(2026, 6, 1)),
        CounterMatchup(hero_id="10001", counter_id="10016", win_rate=0.5918, sample_size=98, updated_at=datetime(2026, 6, 1)),
    ])
    session.add_all([
        HeroStat(hero_id="10049", position=5, tier=1, stat_date=date(2026, 6, 1), win_rate=0.52, pick_rate=0.05, ban_rate=0.01),
        HeroStat(hero_id="10059", position=5, tier=1, stat_date=date(2026, 6, 1), win_rate=0.50, pick_rate=0.08, ban_rate=0.04),
        HeroStat(hero_id="10016", position=5, tier=1, stat_date=date(2026, 6, 1), win_rate=0.55, pick_rate=0.04, ban_rate=0.02),
    ])
    session.commit()


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    init_db(engine)
    sess = make_session_factory(engine)()
    _seed(sess)
    try:
        yield sess
    finally:
        sess.close()


@pytest.fixture
def client(session):
    """TestClient whose get_session dependency yields the seeded in-memory session."""
    app.dependency_overrides[get_session] = lambda: session
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
