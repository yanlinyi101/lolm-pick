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
    stats = {(s["hero_id"], s["position"], s["tier"]): s for s in parse_rank_list(_raw())}
    assert ("10001", 2, 1) in stats
