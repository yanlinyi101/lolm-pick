from datetime import datetime, timezone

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
    now = datetime.now(timezone.utc).replace(tzinfo=None)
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
