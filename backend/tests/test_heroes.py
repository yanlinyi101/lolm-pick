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
