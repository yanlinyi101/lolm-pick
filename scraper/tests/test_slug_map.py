from scraper.slug_map import load_slug_map, slug_to_hero_id


def test_load_slug_map_returns_hero_id_to_slug():
    m = load_slug_map()
    assert m["10001"] == "garen"


def test_slug_to_hero_id_inverts_map():
    inv = slug_to_hero_id()
    assert inv["garen"] == "10001"
    assert inv["yone"] == "10069"


def test_slug_to_hero_id_returns_none_for_unknown():
    inv = slug_to_hero_id()
    assert inv.get("nonexistent-champ") is None
