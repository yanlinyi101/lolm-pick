from scraper.scheduler import build_scheduler


def test_scheduler_registers_two_jobs():
    sched = build_scheduler()
    job_ids = {job.id for job in sched.get_jobs()}
    assert job_ids == {"daily_stats", "weekly_full"}


def test_daily_job_runs_every_day():
    sched = build_scheduler()
    daily = sched.get_job("daily_stats")
    assert "hour" in str(daily.trigger)


def test_weekly_job_runs_weekly():
    sched = build_scheduler()
    weekly = sched.get_job("weekly_full")
    assert "day_of_week" in str(weekly.trigger)
