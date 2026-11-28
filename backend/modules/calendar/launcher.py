from typing import Protocol
from uuid import UUID

from contracts.calendar import CalendarItem


class CalendarRunLauncher(Protocol):
    """Starts an agent run for a calendar item. Scheduled agents bind it."""

    async def launch_calendar_run(self, item: CalendarItem) -> UUID: ...
