from datetime import date, datetime

from scraper.models import CounterMatchup, Hero, HeroStat


def test_hero_roundtrip(session):
    session.add(Hero(
        hero_id="10001", name_zh="盖伦", title="德玛西亚之力",
        alias="gailun", roles=["战士"], lanes=["单人路"],
        avatar_url="http://x/a.png", wildrift_slug="garen",
    ))
    session.commit()
    hero = session.get(Hero, "10001")
    assert hero.name_zh == "盖伦"
    assert hero.roles == ["战士"]
    assert hero.wildrift_slug == "garen"


def test_hero_stat_composite_key(session):
    session.add(HeroStat(
        hero_id="10001", position=2, tier=1, stat_date=date(2026, 6, 1),
        win_rate=0.515, pick_rate=0.099, ban_rate=0.023,
    ))
    session.commit()
    row = session.get(HeroStat, ("10001", 2, 1, date(2026, 6, 1)))
    assert row.win_rate == 0.515


def test_counter_matchup_roundtrip(session):
    session.add(CounterMatchup(
        hero_id="10001", counter_id="10137",
        win_rate=0.564, sample_size=6353, updated_at=datetime(2026, 6, 2),
    ))
    session.commit()
    row = session.get(CounterMatchup, ("10001", "10137"))
    assert row.sample_size == 6353
