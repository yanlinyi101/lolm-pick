from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from scraper.db import init_db, make_engine, make_session_factory
from scraper.sources.hero_list import fetch_hero_list
from scraper.sources.rank_stats import fetch_rank_list
from scraper.sync import run_full_sync, sync_heroes, sync_stats


def _new_session():
    engine = make_engine()
    init_db(engine)
    return make_session_factory(engine)()


def _daily_stats_job():
    """Refresh only the fast daily rate data."""
    sess = _new_session()
    try:
        sync_heroes(sess, fetch_hero_list())
        sync_stats(sess, fetch_rank_list())
    finally:
        sess.close()


def _weekly_full_job():
    """Full sync including counter scraping."""
    sess = _new_session()
    try:
        run_full_sync(sess)
    finally:
        sess.close()


def build_scheduler() -> BackgroundScheduler:
    """Create (but do not start) the scheduler with both jobs registered."""
    sched = BackgroundScheduler(timezone="Asia/Shanghai")
    sched.add_job(
        _daily_stats_job, CronTrigger(hour=5, minute=0),
        id="daily_stats", replace_existing=True,
    )
    sched.add_job(
        _weekly_full_job, CronTrigger(day_of_week="mon", hour=6, minute=0),
        id="weekly_full", replace_existing=True,
    )
    return sched


if __name__ == "__main__":
    import time

    scheduler = build_scheduler()
    scheduler.start()
    print("Scheduler started. Jobs:", [j.id for j in scheduler.get_jobs()])
    try:
        while True:
            time.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
