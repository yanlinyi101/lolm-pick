from sqlalchemy import select
from sqlalchemy.orm import Session

from scraper.models import CounterMatchup, Hero, HeroStat

NEUTRAL = 0.5


def _candidate_pool(session: Session, role: int | None, tier: int) -> list[Hero]:
    """Heroes eligible to be recommended.

    If a role is given, restrict to heroes with a stat row at that position+tier.
    Otherwise, all heroes are eligible.
    """
    if role is not None:
        hero_ids = session.scalars(
            select(HeroStat.hero_id).where(
                HeroStat.position == role, HeroStat.tier == tier
            )
        ).all()
        if not hero_ids:
            return []
        return session.scalars(
            select(Hero).where(Hero.hero_id.in_(set(hero_ids)))
        ).all()
    return session.scalars(select(Hero)).all()


def _winrate_score(session: Session, hero_id: str, role: int | None, tier: int) -> float:
    """Hero's CURRENT win rate at the requested role+tier, or neutral if unavailable.

    Uses only the most recent stat_date. With no role, returns the best win rate
    across positions at that latest date (the hero's best current role).
    """
    # TODO: this runs one query per candidate (N+1). Acceptable for a
    # once-per-champion-select call; batch if it ever becomes hot.
    stmt = select(HeroStat).where(
        HeroStat.hero_id == hero_id, HeroStat.tier == tier
    )
    if role is not None:
        stmt = stmt.where(HeroStat.position == role)
    rows = session.scalars(stmt).all()
    if not rows:
        return NEUTRAL
    latest = max(r.stat_date for r in rows)
    return max(r.win_rate for r in rows if r.stat_date == latest)


def recommend(
    session: Session,
    enemy_hero_ids: list[str],
    role: int | None = None,
    tier: int = 1,
    w_counter: float = 0.7,
    w_winrate: float = 0.3,
    limit: int = 10,
) -> list[dict]:
    """Rank candidate heroes by how well they counter the enemy lineup.

    counter_score = sample-weighted avg win_rate over matchups where the candidate
    is the counter (counter_id) of an enemy; neutral 0.5 if no such matchups.
    final_score = w_counter * counter_score + w_winrate * winrate_score.
    """
    enemies = set(enemy_hero_ids)
    pool = _candidate_pool(session, role, tier)

    candidate_ids = {h.hero_id for h in pool}
    matchup_rows = []
    if enemies and candidate_ids:
        matchup_rows = session.scalars(
            select(CounterMatchup).where(
                CounterMatchup.counter_id.in_(candidate_ids),
                CounterMatchup.hero_id.in_(enemies),
            )
        ).all()

    by_candidate: dict[str, list[CounterMatchup]] = {}
    for m in matchup_rows:
        by_candidate.setdefault(m.counter_id, []).append(m)

    results = []
    for hero in pool:
        if hero.hero_id in enemies:
            continue
        ms = by_candidate.get(hero.hero_id, [])
        if ms:
            total_w = sum(m.sample_size for m in ms) or 1
            counter_score = sum(m.win_rate * m.sample_size for m in ms) / total_w
        else:
            counter_score = NEUTRAL
        winrate_score = _winrate_score(session, hero.hero_id, role, tier)
        final = w_counter * counter_score + w_winrate * winrate_score
        results.append({
            "hero_id": hero.hero_id,
            "name_zh": hero.name_zh,
            "avatar_url": hero.avatar_url,
            "final_score": final,
            "counter_score": counter_score,
            "winrate_score": winrate_score,
            "matchups": [
                {"enemy_hero_id": m.hero_id, "win_rate": m.win_rate, "sample_size": m.sample_size}
                for m in sorted(ms, key=lambda x: x.hero_id)
            ],
        })

    results.sort(key=lambda r: r["final_score"], reverse=True)
    return results[:limit]
