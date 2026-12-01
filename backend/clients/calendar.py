from datetime import date
from typing import TYPE_CHECKING
from uuid import UUID

from contracts.agent import RunView
from contracts.calendar import (
    BeloOrder,
    BillDraft,
    CalendarItem,
    CalendarItemStatus,
    CalendarItemUpdate,
    CalendarWindow,
    Offer,
)

if TYPE_CHECKING:
    from modules.calendar.launcher import CalendarRunLauncher
    from modules.calendar.service import CalendarService


class CalendarClient:
    def __init__(self, service: "CalendarService") -> None:
        self._service = service

    async def plan(self, owner_id: UUID) -> list[CalendarItem]:
        return await self._service.plan(owner_id)

    async def window(self, owner_id: UUID, start: date, end: date) -> CalendarWindow:
        return await self._service.window(owner_id, start, end)

    async def items(self, owner_id: UUID) -> list[CalendarItem]:
        return await self._service.items(owner_id)

    async def item(self, owner_id: UUID, item_id: UUID) -> CalendarItem:
        return await self._service.item(owner_id, item_id)

    async def ready_orders(self, owner_id: UUID) -> list[CalendarItem]:
        return await self._service.ready_orders(owner_id)

    async def runs(self, owner_id: UUID, item_id: UUID) -> list[RunView]:
        return await self._service.runs(owner_id, item_id)

    async def update(
        self, owner_id: UUID, item_id: UUID, change: CalendarItemUpdate
    ) -> CalendarItem:
        return await self._service.update(owner_id, item_id, change)

    async def record_request(
        self, owner_id: UUID, item_id: UUID, status: CalendarItemStatus
    ) -> CalendarItem:
        return await self._service.record_request(owner_id, item_id, status)

    async def mark_paid(self, owner_id: UUID, item_id: UUID) -> CalendarItem:
        return await self._service.mark_paid(owner_id, item_id)

    async def run_now(self, owner_id: UUID, item_id: UUID) -> UUID:
        return await self._service.run_now(owner_id, item_id)

    async def upsert_bill(
        self, owner_id: UUID, draft: BillDraft, salary_day: int | None, scheduled: bool = True
    ) -> CalendarItem:
        return await self._service.upsert_bill(owner_id, draft, salary_day, scheduled)

    async def add_offers(
        self, owner_id: UUID, item_id: UUID, offers: list[Offer]
    ) -> list[CalendarItem]:
        return await self._service.add_offers(owner_id, item_id, offers)

    async def store_order(self, owner_id: UUID, item_id: UUID, order: BeloOrder) -> CalendarItem:
        return await self._service.store_order(owner_id, item_id, order)

    async def finish_run(self, owner_id: UUID, item_id: UUID, run_id: UUID, failed: bool) -> None:
        await self._service.finish_run(owner_id, item_id, run_id, failed)

    def bind_launcher(self, launcher: "CalendarRunLauncher") -> None:
        self._service.bind_launcher(launcher)

    async def run_dispatcher(self) -> None:
        await self._service.run_dispatcher()

    async def dispatch_due(self) -> int:
        return await self._service.dispatch_due()
