# Backend API Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A FastAPI service that serves hero data and counter-pick recommendations from the scraper's PostgreSQL database, with an optional APNs push, packaged for one-command deployment to a cloud VPS.

**Architecture:** A `backend/` Python package (FastAPI + SQLAlchemy) that REUSES `scraper.models` and `scraper.db` as the single source of truth for the schema (those modules import only SQLAlchemy, not the scraper's network deps). Pure recommendation/query services take a DB session and are unit-tested offline against a seeded in-memory SQLite DB; thin FastAPI routes wrap them and are tested via `TestClient`. APNs push is an opt-in module that no-ops when Apple credentials are absent, so the API is fully functional and deployable without an Apple Developer account. Deployment is a Dockerfile + docker-compose (Postgres + API + the scraper's scheduler).

**Tech Stack:** Python 3.12, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0 (via `scraper` package), psycopg, pytest + httpx TestClient, Docker / docker-compose. APNs via PyJWT + httpx HTTP/2 (optional).

---

## File Structure

```
backend/
  pyproject.toml                  # fastapi, uvicorn, pydantic, sqlalchemy, psycopg, lolm-scraper (path dep); dev: pytest, httpx
  .env.example                    # DATABASE_URL, weights, optional APNs vars
  Dockerfile
  backend/
    __init__.py
    config.py                     # Settings: DATABASE_URL, weights, limit, APNs vars
    db.py                         # get_session() FastAPI dependency (reuses scraper.db engine)
    schemas.py                    # Pydantic request/response models
    heroes.py                     # list_heroes(session) -> list[dict]
    recommend.py                  # recommend(session, enemies, role, tier, weights, limit) -> list[dict]
    apns.py                       # send_push(...) — no-op if unconfigured; build_payload(...)
    main.py                       # FastAPI app + routes (/health, /heroes, /picks/recommend)
  tests/
    __init__.py
    conftest.py                   # seeded in-memory SQLite session + TestClient with overridden dependency
    test_heroes.py
    test_recommend.py
    test_apns.py
    test_api.py                   # endpoint integration via TestClient
docker-compose.yml                # repo root: postgres + api + scraper-scheduler
DEPLOY.md                         # repo root: deployment runbook
```

**Recommendation semantics (locked from the data layer's confirmed counter direction):**
`counter_matchups(hero_id, counter_id, win_rate, sample_size)` means **`counter_id` beats `hero_id`** with `win_rate`. So to counter an enemy `E`, a good candidate `C` is one where a row `(hero_id=E, counter_id=C)` has high `win_rate`. For candidate `C` vs an enemy set:
- `counter_score(C)` = sample-weighted average of `win_rate` over rows `{counter_id=C, hero_id ∈ enemies}`; if `C` has no such rows, `counter_score = 0.5` (neutral).
- `winrate_score(C)` = `C`'s `hero_stats.win_rate` at the requested `(position=role, tier)`; if absent, `0.5`.
- `final_score(C)` = `w_counter * counter_score + w_winrate * winrate_score` (weights configurable; defaults 0.7 / 0.3).
- Return the top `limit` candidates by `final_score`, each with the per-enemy matchups that contributed.

---

### Task 1: Scaffold backend package with health endpoint

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/.env.example`
- Create: `backend/backend/__init__.py` (empty)
- Create: `backend/backend/config.py`
- Create: `backend/backend/main.py`
- Create: `backend/tests/__init__.py` (empty)
- Test: `backend/tests/test_api.py`

- [ ] **Step 1: Create `backend/pyproject.toml`**

```toml
[project]
name = "lolm-backend"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.110",
    "uvicorn[standard]>=0.29",
    "pydantic>=2.6",
    "pydantic-settings>=2.2",
    "sqlalchemy>=2.0",
    "psycopg[binary]>=3.1",
    "pyjwt[crypto]>=2.8",
    "httpx>=0.27",
]

[project.optional-dependencies]
dev = ["pytest>=8.0"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"
```

Note: the `scraper` package is already installed editable in the shared `.venv` (from the data-layer work), so `import scraper.models` works during development. The Dockerfile (Task 8) installs it explicitly for production.

- [ ] **Step 2: Create `backend/.env.example`**

```
# Database (same DB the scraper writes to)
DATABASE_URL=postgresql+psycopg://lolm:lolm@localhost:5432/lolm

# Recommendation weights (must sum to 1.0)
WEIGHT_COUNTER=0.7
WEIGHT_WINRATE=0.3
DEFAULT_TIER=1
DEFAULT_LIMIT=10

# APNs (optional — leave blank to disable push; API still returns results in the HTTP response)
APNS_KEY_PATH=
APNS_KEY_ID=
APNS_TEAM_ID=
APNS_BUNDLE_ID=
APNS_USE_SANDBOX=true
```

- [ ] **Step 3: Create empty `backend/backend/__init__.py` and `backend/tests/__init__.py`**

Both empty.

- [ ] **Step 4: Create `backend/backend/config.py`**

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite+pysqlite:///:memory:"
    weight_counter: float = 0.7
    weight_winrate: float = 0.3
    default_tier: int = 1
    default_limit: int = 10

    apns_key_path: str = ""
    apns_key_id: str = ""
    apns_team_id: str = ""
    apns_bundle_id: str = ""
    apns_use_sandbox: bool = True

    @property
    def apns_configured(self) -> bool:
        return bool(
            self.apns_key_path
            and self.apns_key_id
            and self.apns_team_id
            and self.apns_bundle_id
        )


def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 5: Write the failing test `backend/tests/test_api.py`**

```python
from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_health_ok():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
```

- [ ] **Step 6: Run test to verify it fails**

Run: `cd "/Users/xxx/Projects/LOLM pick/backend" && "/Users/xxx/Projects/LOLM pick/.venv/bin/pip" install -e ".[dev]" && "/Users/xxx/Projects/LOLM pick/.venv/bin/python" -m pytest tests/test_api.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'backend.main'`

- [ ] **Step 7: Create `backend/backend/main.py`**

```python
from fastapi import FastAPI

app = FastAPI(title="LOLM Pick Advisor API", version="0.1.0")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
```

- [ ] **Step 8: Run test to verify it passes**

Run: `cd "/Users/xxx/Projects/LOLM pick/backend" && "/Users/xxx/Projects/LOLM pick/.venv/bin/python" -m pytest tests/test_api.py -v`
Expected: PASS (1 passed)

- [ ] **Step 9: Commit**

```bash
cd "/Users/xxx/Projects/LOLM pick"
git add backend/pyproject.toml backend/.env.example backend/backend/__init__.py backend/backend/config.py backend/backend/main.py backend/tests/__init__.py backend/tests/test_api.py
git commit -m "feat(backend): scaffold FastAPI app with health endpoint"
```

---

### Task 2: DB session dependency + seeded test fixtures

**Files:**
- Create: `backend/backend/db.py`
- Create: `backend/tests/conftest.py`
- Test: (exercised by later tasks; this task verifies the fixture seeds correctly via a smoke test in `conftest` usage)

- [ ] **Step 1: Create `backend/backend/db.py`**

```python
from collections.abc import Iterator

from sqlalchemy.orm import Session

from scraper.db import make_engine, make_session_factory
from backend.config import get_settings

_settings = get_settings()
_engine = make_engine(_settings.database_url)
_SessionFactory = make_session_factory(_engine)


def get_session() -> Iterator[Session]:
    """FastAPI dependency yielding a DB session."""
    session = _SessionFactory()
    try:
        yield session
    finally:
        session.close()
```

- [ ] **Step 2: Create `backend/tests/conftest.py`**

```python
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from scraper.db import init_db, make_engine, make_session_factory
from scraper.models import CounterMatchup, Hero, HeroStat
from backend.db import get_session
from backend.main import app


def _seed(session):
    # Heroes: an enemy (Garen) and three candidates that counter him.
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
    # Counter matchups: Garen(10001) is countered by these three (counter_id beats hero_id).
    session.add_all([
        CounterMatchup(hero_id="10001", counter_id="10049", win_rate=0.6103, sample_size=195, updated_at=datetime(2026, 6, 1)),
        CounterMatchup(hero_id="10001", counter_id="10059", win_rate=0.6077, sample_size=130, updated_at=datetime(2026, 6, 1)),
        CounterMatchup(hero_id="10001", counter_id="10016", win_rate=0.5918, sample_size=98, updated_at=datetime(2026, 6, 1)),
    ])
    # Jungle (position 5) win rates at tier 1 for the three candidates.
    session.add_all([
        HeroStat(hero_id="10049", position=5, tier=1, stat_date=date(2026, 6, 1), win_rate=0.52, pick_rate=0.05, ban_rate=0.01),
        HeroStat(hero_id="10059", position=5, tier=1, stat_date=date(2026, 6, 1), win_rate=0.50, pick_rate=0.08, ban_rate=0.04),
        HeroStat(hero_id="10016", position=5, tier=1, stat_date=date(2026, 6, 1), win_rate=0.55, pick_rate=0.04, ban_rate=0.02),
    ])
    session.commit()


@pytest.fixture
def session():
    engine = make_engine("sqlite+pysqlite:///:memory:")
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
```

- [ ] **Step 2b: Smoke-test the fixture by adding a temporary check to `test_api.py`**

Add this test to `backend/tests/test_api.py`:

```python
def test_seeded_session_has_data(session):
    from scraper.models import Hero
    assert session.query(Hero).count() == 4
```

- [ ] **Step 3: Run to verify the fixture seeds correctly**

Run: `cd "/Users/xxx/Projects/LOLM pick/backend" && "/Users/xxx/Projects/LOLM pick/.venv/bin/python" -m pytest tests/test_api.py -v`
Expected: PASS (2 passed — health + seeded data)

- [ ] **Step 4: Commit**

```bash
cd "/Users/xxx/Projects/LOLM pick"
git add backend/backend/db.py backend/tests/conftest.py backend/tests/test_api.py
git commit -m "feat(backend): add DB session dependency and seeded test fixtures"
```

---

### Task 3: Heroes listing service + endpoint

**Files:**
- Create: `backend/backend/heroes.py`
- Create: `backend/backend/schemas.py`
- Modify: `backend/backend/main.py`
- Test: `backend/tests/test_heroes.py`

- [ ] **Step 1: Write the failing test `backend/tests/test_heroes.py`**

```python
from backend.heroes import list_heroes


def test_list_heroes_returns_all(session):
    heroes = list_heroes(session)
    assert len(heroes) == 4


def test_list_heroes_maps_fields(session):
    by_id = {h["hero_id"]: h for h in list_heroes(session)}
    garen = by_id["10001"]
    assert garen["name_zh"] == "盖伦"
    assert garen["title"] == "德玛西亚之力"
    assert garen["alias"] == "gailun"
    assert garen["roles"] == ["战士"]
    assert garen["avatar_url"] == "http://x/garen.png"


def test_list_heroes_sorted_by_hero_id(session):
    ids = [h["hero_id"] for h in list_heroes(session)]
    assert ids == sorted(ids)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd "/Users/xxx/Projects/LOLM pick/backend" && "/Users/xxx/Projects/LOLM pick/.venv/bin/python" -m pytest tests/test_heroes.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'backend.heroes'`

- [ ] **Step 3: Create `backend/backend/heroes.py`**

```python
from sqlalchemy import select
from sqlalchemy.orm import Session

from scraper.models import Hero


def list_heroes(session: Session) -> list[dict]:
    """Return all heroes as dicts, sorted by hero_id."""
    rows = session.scalars(select(Hero).order_by(Hero.hero_id)).all()
    return [
        {
            "hero_id": h.hero_id,
            "name_zh": h.name_zh,
            "title": h.title,
            "alias": h.alias,
            "roles": h.roles,
            "avatar_url": h.avatar_url,
        }
        for h in rows
    ]
```

- [ ] **Step 4: Create `backend/backend/schemas.py`**

```python
from pydantic import BaseModel, Field


class HeroOut(BaseModel):
    hero_id: str
    name_zh: str
    title: str
    alias: str
    roles: list[str]
    avatar_url: str


class MatchupOut(BaseModel):
    enemy_hero_id: str
    win_rate: float
    sample_size: int


class RecommendationOut(BaseModel):
    hero_id: str
    name_zh: str
    avatar_url: str
    final_score: float
    counter_score: float
    winrate_score: float
    matchups: list[MatchupOut]


class RecommendRequest(BaseModel):
    enemy_heroes: list[str] = Field(default_factory=list)
    role: int | None = Field(default=None, ge=1, le=5)
    tier: int | None = Field(default=None, ge=1, le=4)
    limit: int | None = Field(default=None, ge=1, le=50)
    device_token: str | None = None


class RecommendResponse(BaseModel):
    recommendations: list[RecommendationOut]
    push_sent: bool = False
```

- [ ] **Step 5: Add the heroes route to `backend/backend/main.py`** (replace the file with this)

```python
from fastapi import Depends, FastAPI
from sqlalchemy.orm import Session

from backend.db import get_session
from backend.heroes import list_heroes
from backend.schemas import HeroOut

app = FastAPI(title="LOLM Pick Advisor API", version="0.1.0")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/heroes", response_model=list[HeroOut])
def heroes(session: Session = Depends(get_session)) -> list[dict]:
    return list_heroes(session)
```

- [ ] **Step 6: Add the endpoint test to `backend/tests/test_api.py`**

```python
def test_heroes_endpoint(client):
    resp = client.get("/heroes")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 4
    assert body[0]["hero_id"] == "10001"
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `cd "/Users/xxx/Projects/LOLM pick/backend" && "/Users/xxx/Projects/LOLM pick/.venv/bin/python" -m pytest tests/test_heroes.py tests/test_api.py -v`
Expected: PASS (3 heroes-service + 3 api tests)

- [ ] **Step 8: Commit**

```bash
cd "/Users/xxx/Projects/LOLM pick"
git add backend/backend/heroes.py backend/backend/schemas.py backend/backend/main.py backend/tests/test_heroes.py backend/tests/test_api.py
git commit -m "feat(backend): add heroes listing service and endpoint"
```

---

### Task 4: Recommendation service (pure logic)

**Files:**
- Create: `backend/backend/recommend.py`
- Test: `backend/tests/test_recommend.py`

- [ ] **Step 1: Write the failing test `backend/tests/test_recommend.py`**

```python
from backend.recommend import recommend


def test_recommend_ranks_counters_to_enemy(session):
    # Enemy Garen (10001). Shyvana(10049, 0.6103), Lee Sin(10059, 0.6077),
    # Xin Zhao(10016, 0.5918) counter him. With default weights the order should
    # be driven mostly by counter win rate, but Xin Zhao has the best jungle win
    # rate (0.55) so verify the exact scoring below rather than a naive order.
    recs = recommend(session, enemy_hero_ids=["10001"], role=None, tier=1,
                     w_counter=0.7, w_winrate=0.3, limit=10)
    ids = [r["hero_id"] for r in recs]
    # All three counters present; Garen himself never recommended as his own counter.
    assert set(ids) >= {"10049", "10059", "10016"}
    assert "10001" not in ids


def test_recommend_counter_score_is_sample_weighted(session):
    recs = {r["hero_id"]: r for r in recommend(session, enemy_hero_ids=["10001"], tier=1)}
    # Single enemy, single matchup each -> counter_score equals that win_rate.
    assert abs(recs["10049"]["counter_score"] - 0.6103) < 1e-6
    assert abs(recs["10016"]["counter_score"] - 0.5918) < 1e-6


def test_recommend_final_score_combines_weights(session):
    recs = {r["hero_id"]: r for r in recommend(session, enemy_hero_ids=["10001"], role=5, tier=1,
                                               w_counter=0.7, w_winrate=0.3)}
    # Xin Zhao: counter 0.5918, jungle winrate 0.55 -> 0.7*0.5918 + 0.3*0.55 = 0.57926
    xz = recs["10016"]
    assert abs(xz["final_score"] - (0.7 * 0.5918 + 0.3 * 0.55)) < 1e-6
    assert abs(xz["winrate_score"] - 0.55) < 1e-6


def test_recommend_role_filter_excludes_non_role_heroes(session):
    # Only jungle (position 5) heroes have stats; all three candidates are jungle.
    # A role filter to position 5 keeps them. Confirm role filtering returns only
    # heroes that have a stat row at that position.
    recs = recommend(session, enemy_hero_ids=["10001"], role=5, tier=1)
    ids = {r["hero_id"] for r in recs}
    assert ids == {"10049", "10059", "10016"}


def test_recommend_missing_counter_data_uses_neutral(session):
    # Enemy with no counter rows -> every candidate gets neutral counter_score 0.5.
    recs = recommend(session, enemy_hero_ids=["99999"], role=5, tier=1)
    for r in recs:
        assert abs(r["counter_score"] - 0.5) < 1e-6


def test_recommend_respects_limit(session):
    recs = recommend(session, enemy_hero_ids=["10001"], role=5, tier=1, limit=2)
    assert len(recs) == 2


def test_recommend_includes_matchups(session):
    recs = {r["hero_id"]: r for r in recommend(session, enemy_hero_ids=["10001"], tier=1)}
    shyvana = recs["10049"]
    assert shyvana["matchups"] == [{"enemy_hero_id": "10001", "win_rate": 0.6103, "sample_size": 195}]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd "/Users/xxx/Projects/LOLM pick/backend" && "/Users/xxx/Projects/LOLM pick/.venv/bin/python" -m pytest tests/test_recommend.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'backend.recommend'`

- [ ] **Step 3: Create `backend/backend/recommend.py`**

```python
from sqlalchemy import select
from sqlalchemy.orm import Session

from scraper.models import CounterMatchup, Hero, HeroStat

NEUTRAL = 0.5


def _candidate_pool(session: Session, role: int | None, tier: int) -> list[Hero]:
    """Heroes eligible to be recommended.

    If a role is given, restrict to heroes with a stat row at that position+tier.
    Otherwise, all heroes are eligible.
    """
    if role is not None:
        hero_ids = session.scalars(
            select(HeroStat.hero_id).where(
                HeroStat.position == role, HeroStat.tier == tier
            )
        ).all()
        if not hero_ids:
            return []
        return session.scalars(
            select(Hero).where(Hero.hero_id.in_(set(hero_ids)))
        ).all()
    return session.scalars(select(Hero)).all()


def _winrate_score(session: Session, hero_id: str, role: int | None, tier: int) -> float:
    """Hero's win rate at the requested role+tier, or neutral if unavailable.

    With no role, use the hero's best win rate across positions at that tier.
    """
    stmt = select(HeroStat.win_rate).where(
        HeroStat.hero_id == hero_id, HeroStat.tier == tier
    )
    if role is not None:
        stmt = stmt.where(HeroStat.position == role)
    rates = session.scalars(stmt).all()
    return max(rates) if rates else NEUTRAL


def recommend(
    session: Session,
    enemy_hero_ids: list[str],
    role: int | None = None,
    tier: int = 1,
    w_counter: float = 0.7,
    w_winrate: float = 0.3,
    limit: int = 10,
) -> list[dict]:
    """Rank candidate heroes by how well they counter the enemy lineup.

    counter_score = sample-weighted avg win_rate over matchups where the candidate
    is the counter (counter_id) of an enemy; neutral 0.5 if no such matchups.
    final_score = w_counter * counter_score + w_winrate * winrate_score.
    """
    enemies = set(enemy_hero_ids)
    pool = _candidate_pool(session, role, tier)

    # Preload all counter rows where counter_id is a candidate and hero_id is an enemy.
    candidate_ids = {h.hero_id for h in pool}
    matchup_rows = []
    if enemies and candidate_ids:
        matchup_rows = session.scalars(
            select(CounterMatchup).where(
                CounterMatchup.counter_id.in_(candidate_ids),
                CounterMatchup.hero_id.in_(enemies),
            )
        ).all()

    # Group matchups by candidate (counter_id).
    by_candidate: dict[str, list[CounterMatchup]] = {}
    for m in matchup_rows:
        by_candidate.setdefault(m.counter_id, []).append(m)

    results = []
    for hero in pool:
        if hero.hero_id in enemies:
            continue  # never recommend an enemy as its own counter
        ms = by_candidate.get(hero.hero_id, [])
        if ms:
            total_w = sum(m.sample_size for m in ms) or 1
            counter_score = sum(m.win_rate * m.sample_size for m in ms) / total_w
        else:
            counter_score = NEUTRAL
        winrate_score = _winrate_score(session, hero.hero_id, role, tier)
        final = w_counter * counter_score + w_winrate * winrate_score
        results.append({
            "hero_id": hero.hero_id,
            "name_zh": hero.name_zh,
            "avatar_url": hero.avatar_url,
            "final_score": final,
            "counter_score": counter_score,
            "winrate_score": winrate_score,
            "matchups": [
                {"enemy_hero_id": m.hero_id, "win_rate": m.win_rate, "sample_size": m.sample_size}
                for m in sorted(ms, key=lambda x: x.hero_id)
            ],
        })

    results.sort(key=lambda r: r["final_score"], reverse=True)
    return results[:limit]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd "/Users/xxx/Projects/LOLM pick/backend" && "/Users/xxx/Projects/LOLM pick/.venv/bin/python" -m pytest tests/test_recommend.py -v`
Expected: PASS (7 passed)

- [ ] **Step 5: Commit**

```bash
cd "/Users/xxx/Projects/LOLM pick"
git add backend/backend/recommend.py backend/tests/test_recommend.py
git commit -m "feat(backend): add counter-pick recommendation service"
```

---

### Task 5: Recommend endpoint

**Files:**
- Modify: `backend/backend/main.py`
- Test: `backend/tests/test_api.py`

- [ ] **Step 1: Add the recommend endpoint to `backend/backend/main.py`** (replace the file)

```python
from fastapi import Depends, FastAPI
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.db import get_session
from backend.heroes import list_heroes
from backend.recommend import recommend
from backend.schemas import HeroOut, RecommendRequest, RecommendResponse

app = FastAPI(title="LOLM Pick Advisor API", version="0.1.0")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/heroes", response_model=list[HeroOut])
def heroes(session: Session = Depends(get_session)) -> list[dict]:
    return list_heroes(session)


@app.post("/picks/recommend", response_model=RecommendResponse)
def picks_recommend(
    req: RecommendRequest,
    session: Session = Depends(get_session),
) -> RecommendResponse:
    settings = get_settings()
    recs = recommend(
        session,
        enemy_hero_ids=req.enemy_heroes,
        role=req.role,
        tier=req.tier or settings.default_tier,
        w_counter=settings.weight_counter,
        w_winrate=settings.weight_winrate,
        limit=req.limit or settings.default_limit,
    )
    return RecommendResponse(recommendations=recs, push_sent=False)
```

- [ ] **Step 2: Add endpoint tests to `backend/tests/test_api.py`**

```python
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
    # No enemies -> ranked by winrate only, neutral counter scores.
    for r in resp.json()["recommendations"]:
        assert abs(r["counter_score"] - 0.5) < 1e-6
```

- [ ] **Step 3: Run tests to verify they pass**

Run: `cd "/Users/xxx/Projects/LOLM pick/backend" && "/Users/xxx/Projects/LOLM pick/.venv/bin/python" -m pytest tests/test_api.py -v`
Expected: PASS (health + seeded + heroes + 3 recommend endpoint tests)

- [ ] **Step 4: Commit**

```bash
cd "/Users/xxx/Projects/LOLM pick"
git add backend/backend/main.py backend/tests/test_api.py
git commit -m "feat(backend): add /picks/recommend endpoint"
```

---

### Task 6: APNs push module (optional, no-op without credentials)

**Files:**
- Create: `backend/backend/apns.py`
- Test: `backend/tests/test_apns.py`

- [ ] **Step 1: Write the failing test `backend/tests/test_apns.py`**

```python
from backend.apns import build_payload, send_push
from backend.config import Settings


def test_build_payload_summarizes_top_recommendations():
    recs = [
        {"name_zh": "希瓦娜"}, {"name_zh": "李青"}, {"name_zh": "赵信"}, {"name_zh": "亚托克斯"},
    ]
    payload = build_payload(recs)
    # Top 3 names appear in the alert body; the 4th does not.
    assert "希瓦娜" in payload["aps"]["alert"]["body"]
    assert "李青" in payload["aps"]["alert"]["body"]
    assert "赵信" in payload["aps"]["alert"]["body"]
    assert "亚托克斯" not in payload["aps"]["alert"]["body"]


def test_build_payload_handles_empty():
    payload = build_payload([])
    assert "aps" in payload


def test_send_push_noop_when_unconfigured():
    settings = Settings(apns_key_path="", apns_key_id="", apns_team_id="", apns_bundle_id="")
    result = send_push(settings, device_token="abc", recommendations=[{"name_zh": "希瓦娜"}])
    assert result is False  # not configured -> no push attempted


def test_send_push_noop_when_no_device_token():
    settings = Settings(
        apns_key_path="/tmp/key.p8", apns_key_id="K", apns_team_id="T", apns_bundle_id="com.x.y"
    )
    result = send_push(settings, device_token=None, recommendations=[{"name_zh": "希瓦娜"}])
    assert result is False  # no device token -> no push
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd "/Users/xxx/Projects/LOLM pick/backend" && "/Users/xxx/Projects/LOLM pick/.venv/bin/python" -m pytest tests/test_apns.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'backend.apns'`

- [ ] **Step 3: Create `backend/backend/apns.py`**

```python
import time

import httpx
import jwt

from backend.config import Settings

APNS_PROD = "https://api.push.apple.com"
APNS_SANDBOX = "https://api.sandbox.push.apple.com"


def build_payload(recommendations: list[dict]) -> dict:
    """Build the APNs payload summarizing the top 3 recommended heroes."""
    top = [r.get("name_zh", "") for r in recommendations[:3]]
    body = "推荐：" + " ".join(top) + " 克制当前对手阵容" if top else "已生成选人建议"
    return {
        "aps": {
            "alert": {"title": "LOLM 选人建议", "body": body},
            "sound": "default",
        }
    }


def _make_jwt(settings: Settings) -> str:
    with open(settings.apns_key_path, "r", encoding="utf-8") as f:
        key = f.read()
    return jwt.encode(
        {"iss": settings.apns_team_id, "iat": int(time.time())},
        key,
        algorithm="ES256",
        headers={"kid": settings.apns_key_id},
    )


def send_push(settings: Settings, device_token: str | None, recommendations: list[dict]) -> bool:
    """Send an APNs push. Returns True if sent, False if skipped or failed.

    No-ops (returns False) when APNs is not configured or no device token is given,
    so the API works without an Apple Developer account.
    """
    if not settings.apns_configured or not device_token:
        return False
    base = APNS_SANDBOX if settings.apns_use_sandbox else APNS_PROD
    token = _make_jwt(settings)
    payload = build_payload(recommendations)
    try:
        with httpx.Client(http2=True, timeout=10) as client:
            resp = client.post(
                f"{base}/3/device/{device_token}",
                headers={
                    "authorization": f"bearer {token}",
                    "apns-topic": settings.apns_bundle_id,
                    "apns-push-type": "alert",
                },
                json=payload,
            )
        return resp.status_code == 200
    except Exception as exc:  # network/credential errors must not break the API
        print(f"[apns] push failed: {exc}")
        return False
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd "/Users/xxx/Projects/LOLM pick/backend" && "/Users/xxx/Projects/LOLM pick/.venv/bin/python" -m pytest tests/test_apns.py -v`
Expected: PASS (4 passed)

Note: HTTP/2 in httpx requires the `h2` package. It is pulled in transitively by `httpx`'s `http2` extra; if an ImportError for `h2` occurs at runtime, add `"httpx[http2]>=0.27"` to `backend/pyproject.toml` dependencies and re-install. The tests above never hit the network (no-op paths), so they pass regardless.

- [ ] **Step 5: Commit**

```bash
cd "/Users/xxx/Projects/LOLM pick"
git add backend/backend/apns.py backend/tests/test_apns.py
git commit -m "feat(backend): add optional APNs push module"
```

---

### Task 7: Wire optional push into the recommend endpoint

**Files:**
- Modify: `backend/backend/main.py`
- Test: `backend/tests/test_api.py`

- [ ] **Step 1: Update the recommend endpoint in `backend/backend/main.py`** to call `send_push`

Replace the `picks_recommend` function (and add the import `from backend.apns import send_push`) so the full file reads:

```python
from fastapi import Depends, FastAPI
from sqlalchemy.orm import Session

from backend.apns import send_push
from backend.config import get_settings
from backend.db import get_session
from backend.heroes import list_heroes
from backend.recommend import recommend
from backend.schemas import HeroOut, RecommendRequest, RecommendResponse

app = FastAPI(title="LOLM Pick Advisor API", version="0.1.0")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/heroes", response_model=list[HeroOut])
def heroes(session: Session = Depends(get_session)) -> list[dict]:
    return list_heroes(session)


@app.post("/picks/recommend", response_model=RecommendResponse)
def picks_recommend(
    req: RecommendRequest,
    session: Session = Depends(get_session),
) -> RecommendResponse:
    settings = get_settings()
    recs = recommend(
        session,
        enemy_hero_ids=req.enemy_heroes,
        role=req.role,
        tier=req.tier or settings.default_tier,
        w_counter=settings.weight_counter,
        w_winrate=settings.weight_winrate,
        limit=req.limit or settings.default_limit,
    )
    push_sent = send_push(settings, device_token=req.device_token, recommendations=recs)
    return RecommendResponse(recommendations=recs, push_sent=push_sent)
```

- [ ] **Step 2: Add a test confirming push stays False without credentials in `backend/tests/test_api.py`**

```python
def test_recommend_endpoint_push_false_without_apns(client):
    resp = client.post(
        "/picks/recommend",
        json={"enemy_heroes": ["10001"], "role": 5, "tier": 1, "device_token": "devicetoken123"},
    )
    assert resp.status_code == 200
    # APNs unconfigured in tests -> push_sent must be False, results still returned.
    assert resp.json()["push_sent"] is False
    assert len(resp.json()["recommendations"]) == 3
```

- [ ] **Step 3: Run the full test suite**

Run: `cd "/Users/xxx/Projects/LOLM pick/backend" && "/Users/xxx/Projects/LOLM pick/.venv/bin/python" -m pytest -v`
Expected: PASS (all backend tests green)

- [ ] **Step 4: Commit**

```bash
cd "/Users/xxx/Projects/LOLM pick"
git add backend/backend/main.py backend/tests/test_api.py
git commit -m "feat(backend): fire optional APNs push from recommend endpoint"
```

---

### Task 8: Dockerization + deploy runbook

**Files:**
- Create: `backend/Dockerfile`
- Create: `docker-compose.yml` (repo root)
- Create: `DEPLOY.md` (repo root)

- [ ] **Step 1: Create `backend/Dockerfile`**

```dockerfile
FROM python:3.12-slim

WORKDIR /app

# Install the scraper package (provides shared models) and the backend.
COPY scraper /app/scraper
COPY backend /app/backend

RUN pip install --no-cache-dir -e /app/scraper && \
    pip install --no-cache-dir -e /app/backend

WORKDIR /app/backend

EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Note: the build context must be the repo root so both `scraper/` and `backend/` are available. The compose file (next step) sets that context.

- [ ] **Step 2: Create `docker-compose.yml` at the repo root**

```yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_USER: lolm
      POSTGRES_PASSWORD: lolm
      POSTGRES_DB: lolm
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U lolm"]
      interval: 5s
      timeout: 5s
      retries: 5

  api:
    build:
      context: .
      dockerfile: backend/Dockerfile
    environment:
      DATABASE_URL: postgresql+psycopg://lolm:lolm@db:5432/lolm
    ports:
      - "8000:8000"
    depends_on:
      db:
        condition: service_healthy

  scheduler:
    build:
      context: .
      dockerfile: backend/Dockerfile
    environment:
      DATABASE_URL: postgresql+psycopg://lolm:lolm@db:5432/lolm
    command: ["python", "-m", "scraper.scheduler"]
    working_dir: /app/scraper
    depends_on:
      db:
        condition: service_healthy

volumes:
  pgdata:
```

- [ ] **Step 3: Create `DEPLOY.md` at the repo root**

````markdown
# Deployment

## Local / VPS with Docker Compose

Prerequisites: Docker + Docker Compose on the host.

```bash
# 1. Build and start Postgres, the API, and the scraper scheduler
docker compose up -d --build

# 2. Seed the database immediately (the scheduler otherwise waits for its cron time)
docker compose run --rm scheduler python -m scraper.sync

# 3. Verify
curl http://localhost:8000/health
curl http://localhost:8000/heroes | head
curl -X POST http://localhost:8000/picks/recommend \
  -H 'Content-Type: application/json' \
  -d '{"enemy_heroes":["10001"],"role":5,"tier":1}'
```

The API listens on port 8000. Put a reverse proxy (Caddy/nginx) in front for TLS.

## Configuration

All config is via environment variables (see `backend/.env.example`):
- `DATABASE_URL` — Postgres connection string.
- `WEIGHT_COUNTER` / `WEIGHT_WINRATE` — recommendation weights (sum to 1.0).
- `APNS_*` — optional; leave blank to disable push. The API still returns
  recommendations in the HTTP response without APNs configured.

## Data freshness

The `scheduler` service runs the scraper: stats daily (05:00 Asia/Shanghai),
full sync incl. counters weekly (Mon 06:00). Run `docker compose run --rm
scheduler python -m scraper.sync` any time to refresh immediately.
````

- [ ] **Step 4: Validate compose config is well-formed**

Run: `cd "/Users/xxx/Projects/LOLM pick" && docker compose config >/dev/null && echo "compose OK"`
Expected: prints `compose OK` (validates YAML + interpolation). If Docker is not installed on the dev machine, skip this step and validate during deployment instead — note that in the commit.

- [ ] **Step 5: Commit**

```bash
cd "/Users/xxx/Projects/LOLM pick"
git add backend/Dockerfile docker-compose.yml DEPLOY.md
git commit -m "feat(backend): add Dockerfile, docker-compose, and deploy runbook"
```

---

## Definition of Done

- `cd backend && pytest` passes all tests.
- `uvicorn backend.main:app` serves `/health`, `/heroes`, `/picks/recommend` against the live Postgres DB populated by the scraper.
- `docker compose up --build` brings up Postgres + API + scheduler; `/picks/recommend` returns correct counters for a real enemy after a sync.
- APNs push is optional and no-ops cleanly without Apple credentials.

## Out of Scope (this plan)
- Redis caching (the recommend query is sub-millisecond; revisit if load demands).
- Auth / rate limiting (add a reverse-proxy layer or API key before public exposure).
- Real APNs delivery end-to-end (requires the iOS app + Apple Developer credentials; the module and wiring are ready for when those exist).

## Remaining Work (added 2026-06-02)
The backend is complete and deployable (PR #2). To make it *actually running* in the cloud,
the user must provide a VPS/host; steps are in `DEPLOY.md`.
See **`docs/superpowers/plans/2026-06-02-remaining-work.md` §2** for the deployment checklist
and §3 for optional enhancements (APNs, weighting dimensions, Redis, auth).
