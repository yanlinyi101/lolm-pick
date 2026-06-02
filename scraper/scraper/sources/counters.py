# WIN-RATE DIRECTION (CONFIRMED against live wildriftcounter.com, 2026-06-02):
# A wildriftcounter page for hero X is titled "How to counter X" and lists the
# champions you would PICK TO BEAT X, sorted by their win rate against X (descending).
# The page text states: "Choosing a champion to solo {X} ... based on win rate will
# make it easier for you when facing him." So for a returned row, `win_rate` is the
# OPPONENT's (listed champion's) win rate vs the page champion; >0.5 means
# opponent_slug COUNTERS page_slug. (On garen's page the shyvana row = 0.6103 =>
# Shyvana beats Garen 61%, i.e. Shyvana counters Garen.)
#
# This means: page_slug = the hero being countered, opponent_slug = the counter.
# In storage (sync.py), page hero -> CounterMatchup.hero_id and opponent -> counter_id,
# so `counter_id` beats `hero_id` with the stored win_rate. This matches the spec.
#
# Note: reciprocal pairs across pages do NOT sum to ~1.0 (observed 1.01-1.20) because
# the site's per-page samples are small and independently computed (e.g. 195 games);
# do NOT assume opponent_wr = 1 - page_wr. Direction is taken from the page's stated
# purpose ("counters of X"), confirmed by reading the live page, not from the sum.

import re

import httpx
from bs4 import BeautifulSoup

COUNTER_URL_TEMPLATE = "https://wildriftcounter.com/champions/{slug}/"

# Matches "vs Garen vs Shyvana" -> captures "Shyvana"
_MATCHUP_RE = re.compile(r"vs\s+.+?\s+vs\s+(.+)", re.IGNORECASE)


def to_slug(name: str) -> str:
    """Normalize a champion display name to a wildriftcounter URL slug.

    Apostrophes are dropped with no separator (Kai'Sa -> kaisa); every other
    run of non-alphanumeric characters (spaces, periods, ampersands) collapses
    to a single hyphen (Dr. Mundo -> dr-mundo, Nunu & Willump -> nunu-willump).
    This must match the slug values in slug_map.json so opponent lookups hit.
    """
    name = name.replace("'", "").replace("’", "").lower()
    name = re.sub(r"[^a-z0-9]+", "-", name)
    return name.strip("-")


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
        # Live data is messy: win rates may use a comma decimal separator and a
        # space before "%" (e.g. "46,04 %"), while game counts use a comma as a
        # thousands separator (e.g. "12,216"). Comma means opposite things in the
        # two fields, so normalize each separately.
        rate_clean = rate_text.rstrip("%").strip().replace(",", ".")
        games_clean = games_text.replace(",", "").strip()
        rows.append({
            "page_slug": page_slug,
            "opponent_slug": to_slug(opponent),
            "win_rate": round(float(rate_clean) / 100, 4),
            "games": int(games_clean),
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
