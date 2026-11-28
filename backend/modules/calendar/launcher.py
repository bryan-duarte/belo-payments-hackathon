from typing import Protocol
from uuid import UUID

from contracts.agent import RunView
from contracts.calendar import CalendarItem


class CalendarRunLauncher(Protocol):
    """Starts agent runs for calendar items and lists them. Scheduled agents bind it."""

    async def launch_calendar_run(self, item: CalendarItem) -> UUID: ...

    async def runs_for_items(self, owner_id: UUID, item_ids: list[UUID]) -> list[RunView]: ...
