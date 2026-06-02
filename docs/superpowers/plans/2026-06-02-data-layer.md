# Data Layer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python service that fetches LOLM hero data, daily win/pick/ban rates, and counter-matchup data from public sources, then stores them in a database for the recommendation backend to query.

**Architecture:** A small `scraper` Python package with three source modules (each = fetch + pure parse function), SQLAlchemy 2.0 models stored in PostgreSQL (SQLite for tests), an idempotent sync orchestrator that upserts parsed data, and an APScheduler runner for periodic syncs. Parsing is separated from fetching so all parsers are tested offline against recorded fixtures.

**Tech Stack:** Python 3.12, httpx, BeautifulSoup4 (lxml), SQLAlchemy 2.0, psycopg (PostgreSQL driver), APScheduler, pytest, python-dotenv.

---

## File Structure

```
scraper/
  pyproject.toml                      # deps + pytest config
  .env.example                        # DATABASE_URL template
  scraper/
    __init__.py
    config.py                         # loads DATABASE_URL from env
    db.py                             # engine + session factory + create_all
    models.py                         # Hero, HeroStat, CounterMatchup
    slug_map.json                     # hero_id -> wildriftcounter slug (138 entries)
    slug_map.py                       # loads + inverts slug_map.json
    sources/
      __init__.py
      hero_list.py                    # fetch + parse hero master data
      rank_stats.py                   # fetch + parse win/pick/ban rates
      counters.py                     # fetch + parse counter matchups
    sync.py                           # upsert orchestration + CLI entrypoint
    scheduler.py                      # APScheduler job registration
  tests/
    __init__.py
    conftest.py                       # in-memory DB session fixture
    fixtures/
      hero_list.json
      rank_list.json
      counter_garen.html
    test_config.py
    test_models.py
    test_hero_list.py
    test_rank_stats.py
    test_counters.py
    test_slug_map.py
    test_sync.py
    test_scheduler.py
```

**Key design decisions baked into this plan:**
- `roles` and `lanes` are stored as JSON columns (not SQL `ARRAY`) so the same models run on SQLite in tests and PostgreSQL in production.
- Every source module exposes a pure `parse_*(raw)` function (no network) plus a thin `fetch_*()` wrapper. Tests only exercise the parsers against fixtures.
- Sync functions are idempotent upserts keyed on natural keys, so re-running a sync never duplicates rows.

---

### Task 1: Scaffold the scraper project

**Files:**
- Create: `scraper/pyproject.toml`
- Create: `scraper/.env.example`
- Create: `scraper/scraper/__init__.py` (empty)
- Create: `scraper/scraper/config.py`
- Create: `scraper/tests/__init__.py` (empty)
- Test: `scraper/tests/test_config.py`

- [ ] **Step 1: Create `scraper/pyproject.toml`**

```toml
[project]
name = "lolm-scraper"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "httpx>=0.27",
    "beautifulsoup4>=4.12",
    "lxml>=5.0",
    "sqlalchemy>=2.0",
    "psycopg[binary]>=3.1",
    "apscheduler>=3.10",
    "python-dotenv>=1.0",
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

- [ ] **Step 2: Create `scraper/.env.example`**

```
# PostgreSQL connection string used in production.
# Tests ignore this and use an in-memory SQLite DB.
DATABASE_URL=postgresql+psycopg://lolm:lolm@localhost:5432/lolm
```

- [ ] **Step 3: Create empty `scraper/scraper/__init__.py` and `scraper/tests/__init__.py`**

Both files are empty. They mark the directories as Python packages.

- [ ] **Step 4: Write the failing test `scraper/tests/test_config.py`**

```python
import os

from scraper.config import get_database_url


def test_get_database_url_reads_env(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@h:5432/db")
    assert get_database_url() == "postgresql+psycopg://u:p@h:5432/db"


def test_get_database_url_defaults_to_sqlite(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert get_database_url() == "sqlite+pysqlite:///:memory:"
```

- [ ] **Step 5: Run test to verify it fails**

Run: `cd scraper && python -m pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scraper.config'`

- [ ] **Step 6: Create `scraper/scraper/config.py`**

```python
import os

from dotenv import load_dotenv

load_dotenv()

_DEFAULT_SQLITE = "sqlite+pysqlite:///:memory:"


def get_database_url() -> str:
    """Return the DB URL from env, defaulting to in-memory SQLite."""
    return os.environ.get("DATABASE_URL", _DEFAULT_SQLITE)
```

- [ ] **Step 7: Install deps and run test to verify it passes**

Run: `cd scraper && pip install -e ".[dev]" && python -m pytest tests/test_config.py -v`
Expected: PASS (2 passed)

- [ ] **Step 8: Commit**

```bash
git add scraper/pyproject.toml scraper/.env.example scraper/scraper/__init__.py scraper/scraper/config.py scraper/tests/__init__.py scraper/tests/test_config.py
git commit -m "feat(scraper): scaffold project with config loader"
```

---

### Task 2: Define database models

**Files:**
- Create: `scraper/scraper/db.py`
- Create: `scraper/scraper/models.py`
- Create: `scraper/tests/conftest.py`
- Test: `scraper/tests/test_models.py`

- [ ] **Step 1: Create `scraper/scraper/db.py`**

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from scraper.config import get_database_url


class Base(DeclarativeBase):
    pass


def make_engine(url: str | None = None):
    return create_engine(url or get_database_url(), future=True)


def make_session_factory(engine):
    return sessionmaker(bind=engine, future=True, expire_on_commit=False)


def init_db(engine) -> None:
    """Create all tables. Safe to call repeatedly."""
    Base.metadata.create_all(engine)
```

- [ ] **Step 2: Create `scraper/scraper/models.py`**

```python
from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from scraper.db import Base


class Hero(Base):
    __tablename__ = "heroes"

    hero_id: Mapped[str] = mapped_column(String, primary_key=True)
    name_zh: Mapped[str] = mapped_column(String)
    title: Mapped[str] = mapped_column(String, default="")
    alias: Mapped[str] = mapped_column(String, default="")
    roles: Mapped[list] = mapped_column(JSON, default=list)
    lanes: Mapped[list] = mapped_column(JSON, default=list)
    avatar_url: Mapped[str] = mapped_column(String, default="")
    wildrift_slug: Mapped[str] = mapped_column(String, default="")


class HeroStat(Base):
    __tablename__ = "hero_stats"

    hero_id: Mapped[str] = mapped_column(String, primary_key=True)
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    tier: Mapped[int] = mapped_column(Integer, primary_key=True)
    stat_date: Mapped[date] = mapped_column(Date, primary_key=True)
    win_rate: Mapped[float] = mapped_column(Float)
    pick_rate: Mapped[float] = mapped_column(Float)
    ban_rate: Mapped[float] = mapped_column(Float)


class CounterMatchup(Base):
    __tablename__ = "counter_matchups"

    hero_id: Mapped[str] = mapped_column(String, primary_key=True)
    counter_id: Mapped[str] = mapped_column(String, primary_key=True)
    win_rate: Mapped[float] = mapped_column(Float)
    sample_size: Mapped[int] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(DateTime)
```

- [ ] **Step 3: Create `scraper/tests/conftest.py`**

```python
import pytest

from scraper.db import init_db, make_engine, make_session_factory


@pytest.fixture
def session():
    """In-memory SQLite session with all tables created."""
    engine = make_engine("sqlite+pysqlite:///:memory:")
    init_db(engine)
    factory = make_session_factory(engine)
    sess = factory()
    try:
        yield sess
    finally:
        sess.close()
```

- [ ] **Step 4: Write the failing test `scraper/tests/test_models.py`**

```python
from datetime import date, datetime

from scraper.models import CounterMatchup, Hero, HeroStat


def test_hero_roundtrip(session):
    session.add(Hero(
        hero_id="10001", name_zh="盖伦", title="德玛西亚之力",
        alias="gailun", roles=["战士"], lanes=["单人路"],
        avatar_url="http://x/a.png", wildrift_slug="garen",
    ))
    session.commit()
    hero = session.get(Hero, "10001")
    assert hero.name_zh == "盖伦"
    assert hero.roles == ["战士"]
    assert hero.wildrift_slug == "garen"


def test_hero_stat_composite_key(session):
    session.add(HeroStat(
        hero_id="10001", position=2, tier=1, stat_date=date(2026, 6, 1),
        win_rate=0.515, pick_rate=0.099, ban_rate=0.023,
    ))
    session.commit()
    row = session.get(HeroStat, ("10001", 2, 1, date(2026, 6, 1)))
    assert row.win_rate == 0.515


def test_counter_matchup_roundtrip(session):
    session.add(CounterMatchup(
        hero_id="10001", counter_id="10137",
        win_rate=0.564, sample_size=6353, updated_at=datetime(2026, 6, 2),
    ))
    session.commit()
    row = session.get(CounterMatchup, ("10001", "10137"))
    assert row.sample_size == 6353
```

- [ ] **Step 5: Run test to verify it fails**

Run: `cd scraper && python -m pytest tests/test_models.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scraper.models'` (or `scraper.db`)

- [ ] **Step 6: Verify implementation already written**

The models and db modules were created in Steps 1-2. No new code needed.

- [ ] **Step 7: Run test to verify it passes**

Run: `cd scraper && python -m pytest tests/test_models.py -v`
Expected: PASS (3 passed)

- [ ] **Step 8: Commit**

```bash
git add scraper/scraper/db.py scraper/scraper/models.py scraper/tests/conftest.py scraper/tests/test_models.py
git commit -m "feat(scraper): add SQLAlchemy models and test session fixture"
```

---

### Task 3: Hero list source (fetch + parse)

**Files:**
- Create: `scraper/scraper/sources/__init__.py` (empty)
- Create: `scraper/scraper/sources/hero_list.py`
- Create: `scraper/tests/fixtures/hero_list.json`
- Test: `scraper/tests/test_hero_list.py`

- [ ] **Step 1: Create empty `scraper/scraper/sources/__init__.py`**

Empty file marking the package.

- [ ] **Step 2: Create `scraper/tests/fixtures/hero_list.json`**

```json
{
  "heroList": {
    "10001": {
      "heroId": "10001",
      "name": "盖伦",
      "title": "德玛西亚之力",
      "roles": ["战士"],
      "lane": "单人路",
      "avatar": "https://game.gtimg.cn/H_S_10001.png",
      "alias": "gailun"
    },
    "10002": {
      "heroId": "10002",
      "name": "亚托克斯",
      "title": "暗裔剑魔",
      "roles": ["战士"],
      "lane": "单人路;打野",
      "avatar": "https://game.gtimg.cn/H_S_10002.png",
      "alias": "yatuokesi"
    }
  }
}
```

- [ ] **Step 3: Write the failing test `scraper/tests/test_hero_list.py`**

```python
import json
from pathlib import Path

from scraper.sources.hero_list import parse_hero_list

FIXTURE = Path(__file__).parent / "fixtures" / "hero_list.json"


def _raw():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_parse_returns_all_heroes():
    heroes = parse_hero_list(_raw())
    assert len(heroes) == 2


def test_parse_maps_fields():
    heroes = {h["hero_id"]: h for h in parse_hero_list(_raw())}
    garen = heroes["10001"]
    assert garen["name_zh"] == "盖伦"
    assert garen["title"] == "德玛西亚之力"
    assert garen["alias"] == "gailun"
    assert garen["roles"] == ["战士"]
    assert garen["lanes"] == ["单人路"]
    assert garen["avatar_url"] == "https://game.gtimg.cn/H_S_10001.png"


def test_parse_splits_multi_lane():
    heroes = {h["hero_id"]: h for h in parse_hero_list(_raw())}
    assert heroes["10002"]["lanes"] == ["单人路", "打野"]
```

- [ ] **Step 4: Run test to verify it fails**

Run: `cd scraper && python -m pytest tests/test_hero_list.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scraper.sources.hero_list'`

- [ ] **Step 5: Create `scraper/scraper/sources/hero_list.py`**

```python
import httpx

HERO_LIST_URL = (
    "https://game.gtimg.cn/images/lgamem/act/lrlib/js/heroList/hero_list.js"
)


def parse_hero_list(raw: dict) -> list[dict]:
    """Map the raw heroList payload into normalized hero dicts."""
    heroes = []
    for hero_id, h in raw.get("heroList", {}).items():
        lane = h.get("lane", "") or ""
        lanes = [part for part in lane.split(";") if part]
        heroes.append({
            "hero_id": hero_id,
            "name_zh": h.get("name", ""),
            "title": h.get("title", ""),
            "alias": h.get("alias", ""),
            "roles": list(h.get("roles", [])),
            "lanes": lanes,
            "avatar_url": h.get("avatar", ""),
        })
    return heroes


def fetch_hero_list() -> dict:
    """Fetch the raw hero list JSON from the public CDN."""
    resp = httpx.get(HERO_LIST_URL, headers={"Referer": "https://lolm.qq.com/"}, timeout=15)
    resp.raise_for_status()
    return resp.json()
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd scraper && python -m pytest tests/test_hero_list.py -v`
Expected: PASS (3 passed)

- [ ] **Step 7: Commit**

```bash
git add scraper/scraper/sources/__init__.py scraper/scraper/sources/hero_list.py scraper/tests/fixtures/hero_list.json scraper/tests/test_hero_list.py
git commit -m "feat(scraper): add hero list source with parser"
```

---

### Task 4: Rank stats source (fetch + parse)

**Files:**
- Create: `scraper/scraper/sources/rank_stats.py`
- Create: `scraper/tests/fixtures/rank_list.json`
- Test: `scraper/tests/test_rank_stats.py`

- [ ] **Step 1: Create `scraper/tests/fixtures/rank_list.json`**

```json
{
  "result": 0,
  "data": {
    "1": {
      "5": [
        {
          "hero_id": "10004",
          "position": "5",
          "win_rate": "0.5647",
          "appear_rate": "0.0406",
          "forbid_rate": "0.0017",
          "win_rate_percent": "56.47",
          "appear_rate_percent": "4.06",
          "forbid_rate_percent": "0.17",
          "dtstatdate": "20260601"
        }
      ],
      "2": [
        {
          "hero_id": "10001",
          "position": "2",
          "win_rate": "0.5157",
          "appear_rate": "0.0990",
          "forbid_rate": "0.0238",
          "win_rate_percent": "51.57",
          "appear_rate_percent": "9.90",
          "forbid_rate_percent": "2.38",
          "dtstatdate": "20260601"
        }
      ]
    }
  }
}
```

- [ ] **Step 2: Write the failing test `scraper/tests/test_rank_stats.py`**

```python
import json
from datetime import date
from pathlib import Path

from scraper.sources.rank_stats import parse_rank_list

FIXTURE = Path(__file__).parent / "fixtures" / "rank_list.json"


def _raw():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_parse_flattens_tier_and_position():
    stats = parse_rank_list(_raw())
    assert len(stats) == 2


def test_parse_maps_rates_and_keys():
    stats = {(s["hero_id"], s["position"], s["tier"]): s for s in parse_rank_list(_raw())}
    jungle = stats[("10004", 5, 1)]
    assert jungle["win_rate"] == 0.5647
    assert jungle["pick_rate"] == 0.0406
    assert jungle["ban_rate"] == 0.0017
    assert jungle["stat_date"] == date(2026, 6, 1)


def test_parse_uses_outer_tier_key_not_row_position():
    # tier comes from the data dict key "1"; position from inner key.
    stats = {(s["hero_id"], s["position"], s["tier"]): s for s in parse_rank_list(_raw())}
    assert ("10001", 2, 1) in stats
```

- [ ] **Step 3: Run test to verify it fails**

Run: `cd scraper && python -m pytest tests/test_rank_stats.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scraper.sources.rank_stats'`

- [ ] **Step 4: Create `scraper/scraper/sources/rank_stats.py`**

```python
from datetime import date, datetime

import httpx

RANK_LIST_URL = (
    "https://mlol.qt.qq.com/go/lgame_battle_info/hero_rank_list_v2"
)


def _parse_stat_date(raw_date: str) -> date:
    return datetime.strptime(raw_date, "%Y%m%d").date()


def parse_rank_list(raw: dict) -> list[dict]:
    """Flatten the nested tier -> position -> [rows] payload.

    Tier is taken from the outer dict key, position from the inner key
    (the row's own "position" field is redundant but matches the key).
    """
    out = []
    for tier_key, positions in raw.get("data", {}).items():
        if not isinstance(positions, dict):
            continue
        tier = int(tier_key)
        for pos_key, rows in positions.items():
            position = int(pos_key)
            for row in rows or []:
                out.append({
                    "hero_id": row["hero_id"],
                    "position": position,
                    "tier": tier,
                    "win_rate": float(row["win_rate"]),
                    "pick_rate": float(row["appear_rate"]),
                    "ban_rate": float(row["forbid_rate"]),
                    "stat_date": _parse_stat_date(row["dtstatdate"]),
                })
    return out


def fetch_rank_list() -> dict:
    """Fetch the all-hero rank payload (all tiers and positions)."""
    resp = httpx.get(
        RANK_LIST_URL,
        headers={"Referer": "https://lolm.qq.com/act/a20220818raider/index.html"},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd scraper && python -m pytest tests/test_rank_stats.py -v`
Expected: PASS (3 passed)

- [ ] **Step 6: Commit**

```bash
git add scraper/scraper/sources/rank_stats.py scraper/tests/fixtures/rank_list.json scraper/tests/test_rank_stats.py
git commit -m "feat(scraper): add rank stats source with parser"
```

---

### Task 5: Counter matchup source (fetch + parse)

**Files:**
- Create: `scraper/scraper/sources/counters.py`
- Create: `scraper/tests/fixtures/counter_garen.html`
- Test: `scraper/tests/test_counters.py`

**Note on win-rate direction:** The fixture row `vs Garen vs Shyvana | 61.03%` is the matchup win rate as shown on Garen's page. We treat the *listed opponent* (Shyvana) as the `counter` and the win rate as **the opponent's win rate against the page hero** (i.e. Shyvana beats Garen 61% of the time). Step 7 below verifies this direction against live symmetric data before we rely on it. The parser itself only extracts structure, so the test is direction-agnostic.

- [ ] **Step 1: Create `scraper/tests/fixtures/counter_garen.html`**

```html
<html><body>
<h2>Garen Matchups</h2>
<table>
  <tr><th>Matchups</th><th>Win Rate</th><th>Game</th></tr>
  <tr><td>vs Garen vs Shyvana&nbsp;</td><td>61.03%</td><td>195</td></tr>
  <tr><td>vs Garen vs Lee Sin&nbsp;</td><td>60.77%</td><td>130</td></tr>
  <tr><td>vs Garen vs Xin Zhao</td><td>59.18%</td><td>98</td></tr>
</table>
</body></html>
```

- [ ] **Step 2: Write the failing test `scraper/tests/test_counters.py`**

```python
from pathlib import Path

from scraper.sources.counters import parse_counter_page, to_slug

FIXTURE = Path(__file__).parent / "fixtures" / "counter_garen.html"


def _html():
    return FIXTURE.read_text(encoding="utf-8")


def test_parse_extracts_all_matchup_rows():
    rows = parse_counter_page(_html(), page_slug="garen")
    assert len(rows) == 3


def test_parse_maps_opponent_rate_and_games():
    rows = {r["opponent_slug"]: r for r in parse_counter_page(_html(), page_slug="garen")}
    shyvana = rows["shyvana"]
    assert shyvana["page_slug"] == "garen"
    assert shyvana["win_rate"] == 0.6103
    assert shyvana["games"] == 195


def test_parse_slugifies_multiword_names():
    rows = {r["opponent_slug"]: r for r in parse_counter_page(_html(), page_slug="garen")}
    assert "lee-sin" in rows
    assert "xin-zhao" in rows


def test_to_slug_normalizes_apostrophes_and_spaces():
    assert to_slug("Kai'Sa") == "kaisa"
    assert to_slug("Lee Sin") == "lee-sin"
```

- [ ] **Step 3: Run test to verify it fails**

Run: `cd scraper && python -m pytest tests/test_counters.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scraper.sources.counters'`

- [ ] **Step 4: Create `scraper/scraper/sources/counters.py`**

```python
import re

import httpx
from bs4 import BeautifulSoup

COUNTER_URL_TEMPLATE = "https://wildriftcounter.com/champions/{slug}/"

# Matches "vs Garen vs Shyvana" -> captures "Shyvana"
_MATCHUP_RE = re.compile(r"vs\s+.+?\s+vs\s+(.+)", re.IGNORECASE)


def to_slug(name: str) -> str:
    """Normalize a champion display name to a wildriftcounter URL slug."""
    name = name.replace("\xa0", " ").strip()
    name = name.replace("'", "").replace("’", "")
    name = re.sub(r"\s+", "-", name)
    return name.lower()


def _clean(text: str) -> str:
    return text.replace("\xa0", " ").strip()


def parse_counter_page(html: str, page_slug: str) -> list[dict]:
    """Extract matchup rows from a wildriftcounter champion page.

    Returns dicts with page_slug, opponent_slug, win_rate (0-1), games.
    """
    soup = BeautifulSoup(html, "lxml")
    rows = []
    for tr in soup.find_all("tr"):
        cells = [_clean(td.get_text()) for td in tr.find_all("td")]
        if len(cells) != 3:
            continue  # skips header (th) rows and malformed rows
        matchup, rate_text, games_text = cells
        m = _MATCHUP_RE.match(matchup)
        if not m:
            continue
        opponent = m.group(1).strip()
        if not rate_text.endswith("%"):
            continue
        rows.append({
            "page_slug": page_slug,
            "opponent_slug": to_slug(opponent),
            "win_rate": round(float(rate_text.rstrip("%")) / 100, 4),
            "games": int(games_text),
        })
    return rows


def fetch_counter_page(slug: str) -> str:
    """Fetch the raw HTML of a wildriftcounter champion page."""
    resp = httpx.get(
        COUNTER_URL_TEMPLATE.format(slug=slug),
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.text
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd scraper && python -m pytest tests/test_counters.py -v`
Expected: PASS (4 passed)

- [ ] **Step 6: Commit**

```bash
git add scraper/scraper/sources/counters.py scraper/tests/fixtures/counter_garen.html scraper/tests/test_counters.py
git commit -m "feat(scraper): add counter matchup source with parser"
```

- [ ] **Step 7: Verify win-rate direction against live data (one-time investigation)**

Run this throwaway check to confirm whether the win rate on a page is the opponent's or the page hero's:

```bash
cd scraper && python -c "
from scraper.sources.counters import fetch_counter_page, parse_counter_page
g = {r['opponent_slug']: r['win_rate'] for r in parse_counter_page(fetch_counter_page('garen'), 'garen')}
y = {r['opponent_slug']: r['win_rate'] for r in parse_counter_page(fetch_counter_page('yone'), 'yone')}
print('garen page, yone rate:', g.get('yone'))
print('yone page, garen rate:', y.get('garen'))
print('sum:', (g.get('yone') or 0) + (y.get('garen') or 0))
"
```

Expected: if the two rates sum to ≈1.0, they are opposite perspectives → the win rate on hero X's page is **opponent's win rate vs X**. Record the confirmed direction as a comment at the top of `counters.py`. (If they sum to ≈2.0 or are equal, revisit the mapping in Task 7 before storing.)

- [ ] **Step 8: Commit the documented direction**

```bash
git add scraper/scraper/sources/counters.py
git commit -m "docs(scraper): document confirmed counter win-rate direction"
```

---

### Task 6: Slug map (static data + loader)

**Files:**
- Create: `scraper/scraper/slug_map.json`
- Create: `scraper/scraper/slug_map.py`
- Test: `scraper/tests/test_slug_map.py`

- [ ] **Step 1: Create `scraper/scraper/slug_map.json` (seed with a few entries)**

```json
{
  "10001": "garen",
  "10002": "aatrox",
  "10004": "xin-zhao",
  "10137": "yone"
}
```

Note: this is a seed. The full 138-entry map is built incrementally in Task 9. The loader and tests below work with any subset.

- [ ] **Step 2: Write the failing test `scraper/tests/test_slug_map.py`**

```python
from scraper.slug_map import load_slug_map, slug_to_hero_id


def test_load_slug_map_returns_hero_id_to_slug():
    m = load_slug_map()
    assert m["10001"] == "garen"


def test_slug_to_hero_id_inverts_map():
    inv = slug_to_hero_id()
    assert inv["garen"] == "10001"
    assert inv["yone"] == "10137"


def test_slug_to_hero_id_returns_none_for_unknown():
    inv = slug_to_hero_id()
    assert inv.get("nonexistent-champ") is None
```

- [ ] **Step 3: Run test to verify it fails**

Run: `cd scraper && python -m pytest tests/test_slug_map.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scraper.slug_map'`

- [ ] **Step 4: Create `scraper/scraper/slug_map.py`**

```python
import json
from pathlib import Path

_PATH = Path(__file__).parent / "slug_map.json"


def load_slug_map() -> dict[str, str]:
    """hero_id -> wildriftcounter slug."""
    return json.loads(_PATH.read_text(encoding="utf-8"))


def slug_to_hero_id() -> dict[str, str]:
    """Inverse: wildriftcounter slug -> hero_id."""
    return {slug: hero_id for hero_id, slug in load_slug_map().items()}
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd scraper && python -m pytest tests/test_slug_map.py -v`
Expected: PASS (3 passed)

- [ ] **Step 6: Commit**

```bash
git add scraper/scraper/slug_map.json scraper/scraper/slug_map.py scraper/tests/test_slug_map.py
git commit -m "feat(scraper): add slug map loader with seed data"
```

---

### Task 7: Sync orchestration (idempotent upserts)

**Files:**
- Create: `scraper/scraper/sync.py`
- Test: `scraper/tests/test_sync.py`

- [ ] **Step 1: Write the failing test `scraper/tests/test_sync.py`**

```python
import json
from datetime import date
from pathlib import Path

from scraper.models import CounterMatchup, Hero, HeroStat
from scraper.sync import sync_counters, sync_heroes, sync_stats

FIX = Path(__file__).parent / "fixtures"


def _hero_raw():
    return json.loads((FIX / "hero_list.json").read_text(encoding="utf-8"))


def _rank_raw():
    return json.loads((FIX / "rank_list.json").read_text(encoding="utf-8"))


def _counter_html():
    return (FIX / "counter_garen.html").read_text(encoding="utf-8")


def test_sync_heroes_inserts(session):
    n = sync_heroes(session, _hero_raw())
    assert n == 2
    assert session.get(Hero, "10001").wildrift_slug == "garen"


def test_sync_heroes_is_idempotent(session):
    sync_heroes(session, _hero_raw())
    sync_heroes(session, _hero_raw())
    assert session.query(Hero).count() == 2


def test_sync_heroes_updates_changed_fields(session):
    sync_heroes(session, _hero_raw())
    raw = _hero_raw()
    raw["heroList"]["10001"]["title"] = "新称号"
    sync_heroes(session, raw)
    assert session.get(Hero, "10001").title == "新称号"


def test_sync_stats_inserts(session):
    n = sync_stats(session, _rank_raw())
    assert n == 2
    row = session.get(HeroStat, ("10001", 2, 1, date(2026, 6, 1)))
    assert row.win_rate == 0.5157


def test_sync_stats_is_idempotent(session):
    sync_stats(session, _rank_raw())
    sync_stats(session, _rank_raw())
    assert session.query(HeroStat).count() == 2


def test_sync_counters_maps_slugs_to_hero_ids(session):
    # Garen page lists Xin Zhao (10004) among others; both are in the seed slug map.
    n = sync_counters(session, page_hero_id="10001", html=_counter_html())
    assert n >= 1
    row = session.get(CounterMatchup, ("10001", "10004"))
    assert row is not None
    assert row.sample_size == 98


def test_sync_counters_skips_unmapped_opponents(session):
    # Shyvana and Lee Sin are NOT in the seed slug map -> skipped without error.
    sync_counters(session, page_hero_id="10001", html=_counter_html())
    # Only Xin Zhao (10004) maps from the 3 rows.
    assert session.query(CounterMatchup).count() == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd scraper && python -m pytest tests/test_sync.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scraper.sync'`

- [ ] **Step 3: Create `scraper/scraper/sync.py`**

```python
from datetime import datetime

from scraper.models import CounterMatchup, Hero, HeroStat
from scraper.slug_map import load_slug_map, slug_to_hero_id
from scraper.sources.counters import fetch_counter_page, parse_counter_page
from scraper.sources.hero_list import fetch_hero_list, parse_hero_list
from scraper.sources.rank_stats import fetch_rank_list, parse_rank_list


def sync_heroes(session, raw: dict) -> int:
    """Upsert hero master data. Returns number of heroes processed."""
    slug_map = load_slug_map()
    heroes = parse_hero_list(raw)
    for h in heroes:
        existing = session.get(Hero, h["hero_id"])
        slug = slug_map.get(h["hero_id"], "")
        if existing is None:
            session.add(Hero(
                hero_id=h["hero_id"], name_zh=h["name_zh"], title=h["title"],
                alias=h["alias"], roles=h["roles"], lanes=h["lanes"],
                avatar_url=h["avatar_url"], wildrift_slug=slug,
            ))
        else:
            existing.name_zh = h["name_zh"]
            existing.title = h["title"]
            existing.alias = h["alias"]
            existing.roles = h["roles"]
            existing.lanes = h["lanes"]
            existing.avatar_url = h["avatar_url"]
            existing.wildrift_slug = slug
    session.commit()
    return len(heroes)


def sync_stats(session, raw: dict) -> int:
    """Upsert daily rank stats. Returns number of rows processed."""
    stats = parse_rank_list(raw)
    for s in stats:
        key = (s["hero_id"], s["position"], s["tier"], s["stat_date"])
        existing = session.get(HeroStat, key)
        if existing is None:
            session.add(HeroStat(
                hero_id=s["hero_id"], position=s["position"], tier=s["tier"],
                stat_date=s["stat_date"], win_rate=s["win_rate"],
                pick_rate=s["pick_rate"], ban_rate=s["ban_rate"],
            ))
        else:
            existing.win_rate = s["win_rate"]
            existing.pick_rate = s["pick_rate"]
            existing.ban_rate = s["ban_rate"]
    session.commit()
    return len(stats)


def sync_counters(session, page_hero_id: str, html: str) -> int:
    """Upsert counter matchups parsed from one hero's page.

    Opponents whose slug is not in the slug map are skipped.
    Returns number of matchups stored.
    """
    inv = slug_to_hero_id()
    slug_map = load_slug_map()
    page_slug = slug_map.get(page_hero_id, "")
    rows = parse_counter_page(html, page_slug=page_slug)
    now = datetime.utcnow()
    stored = 0
    for r in rows:
        counter_id = inv.get(r["opponent_slug"])
        if counter_id is None:
            continue
        key = (page_hero_id, counter_id)
        existing = session.get(CounterMatchup, key)
        if existing is None:
            session.add(CounterMatchup(
                hero_id=page_hero_id, counter_id=counter_id,
                win_rate=r["win_rate"], sample_size=r["games"], updated_at=now,
            ))
        else:
            existing.win_rate = r["win_rate"]
            existing.sample_size = r["games"]
            existing.updated_at = now
        stored += 1
    session.commit()
    return stored


def run_full_sync(session) -> dict:
    """Fetch from all live sources and sync into the DB.

    Hero list and stats first (fast), then counters per hero with a slug.
    """
    hero_count = sync_heroes(session, fetch_hero_list())
    stat_count = sync_stats(session, fetch_rank_list())
    counter_count = 0
    for hero_id, slug in load_slug_map().items():
        if not slug:
            continue
        try:
            counter_count += sync_counters(
                session, page_hero_id=hero_id, html=fetch_counter_page(slug)
            )
        except Exception as exc:  # one bad page must not abort the whole run
            print(f"[counters] skip {hero_id}/{slug}: {exc}")
    return {"heroes": hero_count, "stats": stat_count, "counters": counter_count}


if __name__ == "__main__":
    from scraper.db import init_db, make_engine, make_session_factory

    engine = make_engine()
    init_db(engine)
    sess = make_session_factory(engine)()
    result = run_full_sync(sess)
    print(f"Sync complete: {result}")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd scraper && python -m pytest tests/test_sync.py -v`
Expected: PASS (7 passed)

- [ ] **Step 5: Commit**

```bash
git add scraper/scraper/sync.py scraper/tests/test_sync.py
git commit -m "feat(scraper): add idempotent sync orchestration"
```

---

### Task 8: Scheduler (periodic jobs)

**Files:**
- Create: `scraper/scraper/scheduler.py`
- Test: `scraper/tests/test_scheduler.py`

- [ ] **Step 1: Write the failing test `scraper/tests/test_scheduler.py`**

```python
from scraper.scheduler import build_scheduler


def test_scheduler_registers_two_jobs():
    sched = build_scheduler()
    job_ids = {job.id for job in sched.get_jobs()}
    assert job_ids == {"daily_stats", "weekly_full"}


def test_daily_job_runs_every_day():
    sched = build_scheduler()
    daily = sched.get_job("daily_stats")
    # cron trigger fields expose the configured day/hour
    assert "hour" in str(daily.trigger)


def test_weekly_job_runs_weekly():
    sched = build_scheduler()
    weekly = sched.get_job("weekly_full")
    assert "day_of_week" in str(weekly.trigger)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd scraper && python -m pytest tests/test_scheduler.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scraper.scheduler'`

- [ ] **Step 3: Create `scraper/scraper/scheduler.py`**

```python
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from scraper.db import init_db, make_engine, make_session_factory
from scraper.sources.hero_list import fetch_hero_list
from scraper.sources.rank_stats import fetch_rank_list
from scraper.sync import run_full_sync, sync_heroes, sync_stats


def _new_session():
    engine = make_engine()
    init_db(engine)
    return make_session_factory(engine)()


def _daily_stats_job():
    """Refresh only the fast daily rate data."""
    sess = _new_session()
    try:
        sync_heroes(sess, fetch_hero_list())
        sync_stats(sess, fetch_rank_list())
    finally:
        sess.close()


def _weekly_full_job():
    """Full sync including counter scraping."""
    sess = _new_session()
    try:
        run_full_sync(sess)
    finally:
        sess.close()


def build_scheduler() -> BackgroundScheduler:
    """Create (but do not start) the scheduler with both jobs registered."""
    sched = BackgroundScheduler(timezone="Asia/Shanghai")
    sched.add_job(
        _daily_stats_job, CronTrigger(hour=5, minute=0),
        id="daily_stats", replace_existing=True,
    )
    sched.add_job(
        _weekly_full_job, CronTrigger(day_of_week="mon", hour=6, minute=0),
        id="weekly_full", replace_existing=True,
    )
    return sched


if __name__ == "__main__":
    import time

    scheduler = build_scheduler()
    scheduler.start()
    print("Scheduler started. Jobs:", [j.id for j in scheduler.get_jobs()])
    try:
        while True:
            time.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd scraper && python -m pytest tests/test_scheduler.py -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Run the full test suite**

Run: `cd scraper && python -m pytest -v`
Expected: PASS (all tests across all files, ~25 passed)

- [ ] **Step 6: Commit**

```bash
git add scraper/scraper/scheduler.py scraper/tests/test_scheduler.py
git commit -m "feat(scraper): add APScheduler with daily and weekly jobs"
```

---

### Task 9: Build the full slug map and run a live end-to-end sync

**Files:**
- Modify: `scraper/scraper/slug_map.json` (expand to all heroes)

- [ ] **Step 1: Generate the hero_id list from the live hero list**

```bash
cd scraper && python -c "
from scraper.sources.hero_list import fetch_hero_list, parse_hero_list
for h in parse_hero_list(fetch_hero_list()):
    print(h['hero_id'], h['name_zh'], h['alias'])
" | sort -n
```

This prints all ~138 heroes. Use it as the checklist for the slug map.

- [ ] **Step 2: Expand `scraper/scraper/slug_map.json`**

For each hero, map `hero_id` to its wildriftcounter slug. Cross-reference names at `https://wildriftcounter.com/champions/`. Use the `to_slug()` convention (lowercase, spaces→hyphens, apostrophes removed) as the first guess, then verify the page exists. Heroes not present on wildriftcounter (very new releases) get an empty string `""` and are skipped by the counter sync.

Example expanded entries:

```json
{
  "10001": "garen",
  "10002": "aatrox",
  "10003": "",
  "10004": "xin-zhao",
  "10005": "fizz",
  "10137": "yone"
}
```

- [ ] **Step 3: Spin up a local PostgreSQL and run the live sync**

```bash
cd scraper
export DATABASE_URL="postgresql+psycopg://lolm:lolm@localhost:5432/lolm"
python -m scraper.sync
```

Expected output: `Sync complete: {'heroes': 138, 'stats': <several hundred>, 'counters': <hundreds>}`

- [ ] **Step 4: Spot-check the stored data**

```bash
cd scraper && python -c "
from scraper.db import make_engine, make_session_factory
from scraper.models import Hero, HeroStat, CounterMatchup
s = make_session_factory(make_engine())()
print('heroes:', s.query(Hero).count())
print('stats:', s.query(HeroStat).count())
print('counters:', s.query(CounterMatchup).count())
garen = s.get(Hero, '10001')
print('sample hero:', garen.name_zh, garen.wildrift_slug)
"
```

Expected: non-zero counts for all three tables; sample hero prints `盖伦 garen`.

- [ ] **Step 5: Commit the full slug map**

```bash
git add scraper/scraper/slug_map.json
git commit -m "feat(scraper): complete slug map and verify live end-to-end sync"
```

---

## Definition of Done

- `cd scraper && python -m pytest -v` passes all tests.
- `python -m scraper.sync` against a live PostgreSQL populates all three tables with real data.
- Re-running the sync does not create duplicate rows (idempotent).
- The counter win-rate direction is confirmed and documented (Task 5, Step 7).
