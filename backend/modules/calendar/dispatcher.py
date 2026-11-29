"""Wake-or-poll loop: claim the due items with a lease and start one run each."""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID

from contracts.agent import RunView
from contracts.calendar import CalendarItem, CalendarItemKind, CalendarItemStatus
from core.config import CalendarSettings
from core.logging_config import get_logger
from modules.calendar.errors import CalendarItemStateError
from modules.calendar.launcher import CalendarRunLauncher
from modules.calendar.repository import CalendarRepository

logger = get_logger(__name__)

CLAIM_BATCH = 10


class CalendarDispatcher:
    def __init__(self, repository: CalendarRepository, settings: CalendarSettings) -> None:
        self._repository = repository
        self._settings = settings
        self._launcher: CalendarRunLauncher | None = None
        self._launcher_missing_logged = False
        self._wake = asyncio.Event()

    @property
    def can_launch(self) -> bool:
        return self._launcher is not None

    def bind(self, launcher: CalendarRunLauncher) -> None:
        self._launcher = launcher
        self.wake()

    def wake(self) -> None:
        self._wake.set()

    async def run(self) -> None:
        logger.info("calendar_dispatcher_started")
        while True:
            try:
                launched = await self.dispatch_due()
            except Exception:
                logger.exception("calendar_dispatch_pass_failed")
                launched = 0
            if launched >= CLAIM_BATCH:
                continue
            try:
                await asyncio.wait_for(self._wake.wait(), self._settings.poll_interval_s)
            except TimeoutError:
                pass
            self._wake.clear()

    async def dispatch_due(self) -> int:
        """Without a launcher, claim nothing. A failed launch keeps its lease and retries."""
        if self._launcher is None:
            if not self._launcher_missing_logged:
                logger.warning("calendar_launcher_missing")
                self._launcher_missing_logged = True
            return 0
        lease = timedelta(seconds=self._settings.lease_s)
        claimed = await self._repository.claim_due(CLAIM_BATCH, lease)
        for item in claimed:
            try:
                await self.launch(item)
            except CalendarItemStateError as error:
                logger.warning(
                    "calendar_item_not_runnable", item_id=str(item.id), reason=str(error)
                )
                await self._repository.change(
                    item.owner_id, item.id, status=CalendarItemStatus.FAILED.value, lease_until=None
                )
            except Exception:
                logger.exception("calendar_launch_failed", item_id=str(item.id))
        return len(claimed)

    async def runs_for(self, owner_id: UUID, item_ids: list[UUID]) -> list[RunView]:
        if self._launcher is None:
            return []
        return await self._launcher.runs_for_items(owner_id, item_ids)

    async def launch(self, item: CalendarItem) -> UUID:
        if self._launcher is None:
            raise RuntimeError("no calendar launcher is bound")
        if item.kind is CalendarItemKind.RESEARCH and not item.details.get("query"):
            raise CalendarItemStateError("a research item has no query")
        run_id = await self._launcher.launch_calendar_run(item)
        launched_at = datetime.now(UTC)
        if item.kind is CalendarItemKind.RESEARCH:
            next_run_at, status = next_research_run(item, launched_at), CalendarItemStatus.SCHEDULED
        else:
            next_run_at, status = None, CalendarItemStatus.RUNNING
        await self._repository.record_launch(item.id, run_id, launched_at, next_run_at, status)
        return run_id


def next_research_run(item: CalendarItem, launched_at: datetime) -> datetime | None:
    """Step by the frequency until the next run is ahead, so a late claim runs once."""
    if item.next_run_at is None or not item.frequency_days:
        return None
    step = timedelta(days=item.frequency_days)
    next_run_at = item.next_run_at + step
    while next_run_at <= launched_at:
        next_run_at += step
    return next_run_at
