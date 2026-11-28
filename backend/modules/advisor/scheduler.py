from collections.abc import Awaitable, Callable

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from core.config import AdvisorSettings
from core.logging_config import get_logger

logger = get_logger(__name__)

DAILY_SCAN_JOB_ID = "advisor-daily-scan"


class AdvisorScheduler:
    """Runs the daily scan inside the API process.

    One job, no persistence: a restart just waits for the next slot. Replicas each schedule
    the job, and the scan itself takes a Postgres advisory lock so only one of them runs it.
    """

    def __init__(self, settings: AdvisorSettings, job: Callable[[], Awaitable[object]]) -> None:
        self._settings = settings
        self._job = job
        self._scheduler: AsyncIOScheduler | None = None

    def start(self) -> None:
        if not self._settings.schedule_enabled or self._scheduler is not None:
            return
        scheduler = AsyncIOScheduler(timezone="UTC")
        scheduler.add_job(
            self._job,
            CronTrigger(
                hour=self._settings.daily_hour_utc,
                minute=self._settings.daily_minute_utc,
                timezone="UTC",
            ),
            id=DAILY_SCAN_JOB_ID,
            coalesce=True,
            max_instances=1,
            misfire_grace_time=3600,
        )
        scheduler.start()
        self._scheduler = scheduler
        logger.info(
            "advisor_schedule_started",
            hour_utc=self._settings.daily_hour_utc,
            minute_utc=self._settings.daily_minute_utc,
        )

    def stop(self) -> None:
        if self._scheduler is None:
            return
        self._scheduler.shutdown(wait=False)
        self._scheduler = None
        logger.info("advisor_schedule_stopped")

    @property
    def running(self) -> bool:
        return self._scheduler is not None and self._scheduler.running
