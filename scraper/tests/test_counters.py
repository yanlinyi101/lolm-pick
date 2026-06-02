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


def test_to_slug_strips_periods_and_ampersands():
    # These opponents must slugify to match the static slug_map values
    # ("dr-mundo", "nunu-willump") or their matchups are silently dropped.
    assert to_slug("Dr. Mundo") == "dr-mundo"
    assert to_slug("Nunu & Willump") == "nunu-willump"


def test_parse_handles_comma_thousands_in_games():
    # Live data formats large game counts with a thousands separator.
    html = (
        "<table><tr><th>M</th><th>W</th><th>G</th></tr>"
        "<tr><td>vs Garen vs Jinx</td><td>52.10%</td><td>12,216</td></tr></table>"
    )
    rows = parse_counter_page(html, page_slug="garen")
    assert rows[0]["games"] == 12216


def test_parse_handles_comma_decimal_and_space_in_rate():
    # Some rows use a comma decimal separator and a space before the percent sign.
    html = (
        "<table><tr><th>M</th><th>W</th><th>G</th></tr>"
        "<tr><td>vs Rumble vs Garen</td><td>46,04 %</td><td>1,234</td></tr></table>"
    )
    rows = parse_counter_page(html, page_slug="rumble")
    assert rows[0]["win_rate"] == 0.4604
    assert rows[0]["games"] == 1234
