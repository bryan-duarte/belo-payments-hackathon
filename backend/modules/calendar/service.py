import hashlib
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from clients.financial_memory import FinancialMemoryClient
from clients.statements import StatementsClient
from contracts.agent import LIVE_RUN_STATUSES, RunView
from contracts.calendar import (
    PAYABLE_KINDS,
    BeloOrder,
    BillDraft,
    CalendarItem,
    CalendarItemDraft,
    CalendarItemKind,
    CalendarItemStatus,
    CalendarItemUpdate,
    CalendarWindow,
    Offer,
)
from core.config import CalendarSettings
from modules.calendar.dispatcher import CalendarDispatcher
from modules.calendar.errors import CalendarItemStateError, PlannedDateOutOfRangeError
from modules.calendar.launcher import CalendarRunLauncher
from modules.calendar.planner import PlanSettings, plan_drafts
from modules.calendar.projection import project
from modules.calendar.repository import CalendarRepository
from modules.calendar.rules import local_today, planned_pay_date, run_time

OFFER_SOURCE = "research"
BILL_SOURCE = "bill_intake"


@dataclass(frozen=True)
class CalendarDependencies:
    repository: CalendarRepository
    financial_memory: FinancialMemoryClient
    statements: StatementsClient
    settings: CalendarSettings


class CalendarService:
    def __init__(self, dependencies: CalendarDependencies) -> None:
        self._repository = dependencies.repository
        self._financial_memory = dependencies.financial_memory
        self._statements = dependencies.statements
        self._settings = dependencies.settings
        self._dispatcher = CalendarDispatcher(self._repository, self._settings)

    def bind_launcher(self, launcher: CalendarRunLauncher) -> None:
        self._dispatcher.bind(launcher)

    async def run_dispatcher(self) -> None:
        await self._dispatcher.run()

    async def dispatch_due(self) -> int:
        return await self._dispatcher.dispatch_due()

    async def plan(self, owner_id: UUID) -> list[CalendarItem]:
        profile = await self._financial_memory.profile(owner_id)
        statements = await self._statements.list_statements(owner_id)
        settings = PlanSettings(
            today=self._today(),
            timezone=self._settings.timezone,
            research_max_items=self._settings.research_max_items,
            pay_buffer_days=self._settings.pay_buffer_days,
        )
        items = [
            await self._repository.upsert(owner_id, draft)
            for draft in plan_drafts(profile, statements, settings)
        ]
        self._dispatcher.wake()
        return items

    async def window(self, owner_id: UUID, start: date, end: date) -> CalendarWindow:
        items = await self._repository.items(owner_id)
        runs = await self._dispatcher.runs_for(owner_id, [item.id for item in items])
        entries = project(items, runs, start, end, self._settings.timezone)
        return CalendarWindow(start=start, end=end, entries=entries)

    async def items(self, owner_id: UUID) -> list[CalendarItem]:
        return await self._repository.items(owner_id)

    async def item(self, owner_id: UUID, item_id: UUID) -> CalendarItem:
        return await self._repository.get(owner_id, item_id)

    async def ready_orders(self, owner_id: UUID) -> list[CalendarItem]:
        """Payables whose Belo order is ready: the person pays them in Belo, soonest due first."""
        items = await self._repository.items(owner_id)
        ready = [
            item
            for item in items
            if item.kind in PAYABLE_KINDS
            and item.status is CalendarItemStatus.AWAITING_PAYMENT
            and item.order is not None
        ]
        return sorted(ready, key=lambda item: (item.due_date or date.max, item.title))

    async def runs(self, owner_id: UUID, item_id: UUID) -> list[RunView]:
        """Every run of one item, newest first."""
        await self._repository.get(owner_id, item_id)
        runs = await self._dispatcher.runs_for(owner_id, [item_id])
        return sorted(runs, key=lambda run: run.created_at, reverse=True)

    async def update(
        self, owner_id: UUID, item_id: UUID, change: CalendarItemUpdate
    ) -> CalendarItem:
        item = await self._repository.get(owner_id, item_id)
        values: dict[str, object] = {"user_edited": True}
        if change.frequency_days is not None:
            if item.kind is not CalendarItemKind.RESEARCH:
                raise CalendarItemStateError("only a research item has a frequency")
            values["frequency_days"] = change.frequency_days
        if change.planned_date is not None:
            if item.kind not in PAYABLE_KINDS:
                raise CalendarItemStateError("only a bill or a card statement has a planned date")
            self._require_payable_on(item, change.planned_date)
            values["planned_date"] = change.planned_date
            values["next_run_at"] = run_time(change.planned_date, self._settings.timezone)
        if change.paused is not None:
            values["status"] = self._paused_status(item, change.paused).value
        return await self._repository.change(owner_id, item_id, **values)

    async def record_request(
        self, owner_id: UUID, item_id: UUID, status: CalendarItemStatus
    ) -> CalendarItem:
        """Where the Belo transfer request of a bill stands: waiting, blocked or paid.

        Only a bill has a transfer request; any other item stays as it is.
        """
        item = await self._repository.get(owner_id, item_id)
        if item.kind is not CalendarItemKind.BILL:
            return item
        return await self._repository.change(
            owner_id, item_id, status=status.value, next_run_at=None
        )

    async def mark_paid(self, owner_id: UUID, item_id: UUID) -> CalendarItem:
        item = await self._repository.get(owner_id, item_id)
        if item.kind not in PAYABLE_KINDS:
            raise CalendarItemStateError("only a bill or a card statement can be paid")
        return await self._repository.change(
            owner_id, item_id, status=CalendarItemStatus.PAID.value, next_run_at=None
        )

    async def run_now(self, owner_id: UUID, item_id: UUID) -> UUID:
        item = await self._repository.get(owner_id, item_id)
        if item.kind not in (CalendarItemKind.RESEARCH, CalendarItemKind.BILL):
            raise CalendarItemStateError("this item does not run an agent")
        if item.status not in (CalendarItemStatus.SCHEDULED, CalendarItemStatus.FAILED):
            raise CalendarItemStateError(f"the item is {item.status.value}")
        if not self._dispatcher.can_launch:
            raise CalendarItemStateError("calendar runs are not available yet")
        runs = await self._dispatcher.runs_for(owner_id, [item_id])
        if any(run.status in LIVE_RUN_STATUSES for run in runs):
            raise CalendarItemStateError("the item already has a run in progress")
        return await self._dispatcher.launch(item)

    async def upsert_bill(
        self, owner_id: UUID, draft: BillDraft, salary_day: int | None, scheduled: bool = True
    ) -> CalendarItem:
        """`scheduled=False` puts the bill on the calendar with no pay run of its own."""
        today = self._today()
        planned = planned_pay_date(
            draft.due_date, today, salary_day, self._settings.pay_buffer_days
        )
        item = await self._repository.upsert(
            owner_id,
            CalendarItemDraft(
                kind=CalendarItemKind.BILL,
                title=f"Pagar {draft.payee}",
                payee=draft.payee,
                amount=draft.amount,
                due_date=draft.due_date,
                planned_date=planned,
                next_run_at=run_time(planned, self._settings.timezone) if scheduled else None,
                source=BILL_SOURCE,
                source_ref=draft.source_ref,
                fingerprint=draft.fingerprint,
                details={**draft.details, "reference": draft.reference},
            ),
        )
        if scheduled:
            self._dispatcher.wake()
        return item

    async def add_offers(
        self, owner_id: UUID, item_id: UUID, offers: list[Offer]
    ) -> list[CalendarItem]:
        research = await self._repository.get(owner_id, item_id)
        return [
            await self._repository.upsert(owner_id, _offer_draft(research, offer, self._today()))
            for offer in offers
        ]

    async def store_order(self, owner_id: UUID, item_id: UUID, order: BeloOrder) -> CalendarItem:
        item = await self._repository.get(owner_id, item_id)
        if item.kind not in PAYABLE_KINDS:
            raise CalendarItemStateError("only a bill or a card statement takes an order")
        return await self._repository.change(
            owner_id,
            item_id,
            order=order.model_dump(mode="json"),
            status=CalendarItemStatus.AWAITING_PAYMENT.value,
        )

    async def finish_run(self, owner_id: UUID, item_id: UUID, run_id: UUID, failed: bool) -> None:
        item = await self._repository.get(owner_id, item_id)
        values: dict[str, object] = {"last_run_id": run_id}
        if item.kind in PAYABLE_KINDS and item.status is CalendarItemStatus.RUNNING:
            values["status"] = (
                CalendarItemStatus.FAILED.value if failed else CalendarItemStatus.DONE.value
            )
        await self._repository.change(owner_id, item_id, **values)

    def _paused_status(self, item: CalendarItem, paused: bool) -> CalendarItemStatus:
        if paused and item.status is CalendarItemStatus.SCHEDULED:
            return CalendarItemStatus.PAUSED
        if not paused and item.status is CalendarItemStatus.PAUSED:
            return CalendarItemStatus.SCHEDULED
        if paused == (item.status is CalendarItemStatus.PAUSED):
            return item.status
        raise CalendarItemStateError(f"the item is {item.status.value}")

    def _require_payable_on(self, item: CalendarItem, planned_date: date) -> None:
        is_in_the_past = planned_date < self._today()
        is_after_the_due_date = item.due_date is not None and planned_date > item.due_date
        if is_in_the_past or is_after_the_due_date:
            raise PlannedDateOutOfRangeError(str(planned_date))

    def _today(self) -> date:
        return local_today(self._settings.timezone)


def _offer_draft(research: CalendarItem, offer: Offer, today: date) -> CalendarItemDraft:
    identity = f"{offer.title}|{offer.source_url}|{offer.valid_on}"
    digest = hashlib.sha256(identity.encode()).hexdigest()[:16]
    return CalendarItemDraft(
        kind=CalendarItemKind.OFFER,
        title=offer.title,
        subject_key=research.subject_key,
        due_date=offer.valid_on or offer.valid_until or today,
        source=OFFER_SOURCE,
        source_ref=str(research.id),
        fingerprint=f"offer#{research.id}#{digest}",
        details=offer.model_dump(mode="json"),
    )
