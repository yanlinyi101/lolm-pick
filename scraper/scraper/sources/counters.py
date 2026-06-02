# WIN-RATE DIRECTION (CONFIRMED against live wildriftcounter.com, 2026-06-02):
# Each matchup cell reads "vs {PageChampion} vs {Opponent}", so win_rate is the
# PAGE CHAMPION's win rate against the opponent. i.e. for a returned row,
# `win_rate` is page_slug's win rate vs opponent_slug; >0.5 means page_slug beats
# opponent_slug. (On garen's page the shyvana row = 0.6103 => Garen beats Shyvana.)
# The two perspectives are NOT strict mirrors: reciprocal pairs summed to ~1.01-1.20
# (garen<->renekton 1.007, lee-sin 1.147, master-yi 1.171, graves 1.197), so the
# site does not report complementary rates across pages. Direction is taken from the
# matchup string (page champion's own rate), which is unambiguous.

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
