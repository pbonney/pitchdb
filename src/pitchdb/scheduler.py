"""APScheduler setup for daily updates and gap checks."""

import asyncio
import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from pitchdb.config import settings

logger = logging.getLogger(__name__)


def _parse_cron(expr: str) -> dict:
    """Parse a 5-field cron expression into APScheduler kwargs."""
    parts = expr.split()
    if len(parts) != 5:
        raise ValueError(f"Expected 5-field cron expression, got: {expr}")
    return {
        "minute": parts[0],
        "hour": parts[1],
        "day": parts[2],
        "month": parts[3],
        "day_of_week": parts[4],
    }


def _run_daily_update():
    from pitchdb.ingest.daily import daily_update

    logger.info("Scheduler: running daily update")
    asyncio.run(daily_update())


def _run_gap_check():
    from pitchdb.ingest.gaps import check_and_fill_gaps

    logger.info("Scheduler: running gap check")
    asyncio.run(check_and_fill_gaps())


def create_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler()

    daily_cron = _parse_cron(settings.daily_update_cron)
    scheduler.add_job(
        _run_daily_update,
        trigger=CronTrigger(**daily_cron),
        id="daily_update",
        name="Daily pitch ingestion",
        replace_existing=True,
    )

    gap_cron = _parse_cron(settings.gap_check_cron)
    scheduler.add_job(
        _run_gap_check,
        trigger=CronTrigger(**gap_cron),
        id="gap_check",
        name="Gap detection and filling",
        replace_existing=True,
    )

    return scheduler
