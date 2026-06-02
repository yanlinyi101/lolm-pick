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
    n = sync_counters(session, page_hero_id="10001", html=_counter_html())
    assert n >= 1
    row = session.get(CounterMatchup, ("10001", "10016"))
    assert row is not None
    assert row.sample_size == 98


def test_sync_counters_skips_unmapped_opponents(session):
    # One opponent maps (Xin Zhao -> 10016); the other is not a real champion
    # and is absent from the slug map, so it must be skipped.
    html = """
    <table>
      <tr><th>Matchups</th><th>Win Rate</th><th>Game</th></tr>
      <tr><td>vs Garen vs Xin Zhao</td><td>59.18%</td><td>98</td></tr>
      <tr><td>vs Garen vs Notachampion</td><td>55.00%</td><td>42</td></tr>
    </table>
    """
    stored = sync_counters(session, page_hero_id="10001", html=html)
    assert stored == 1
    assert session.query(CounterMatchup).count() == 1
    assert session.get(CounterMatchup, ("10001", "10016")) is not None
