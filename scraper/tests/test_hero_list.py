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
