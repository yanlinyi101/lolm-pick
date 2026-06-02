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
