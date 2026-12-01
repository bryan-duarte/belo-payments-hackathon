import asyncio
from uuid import UUID

from clients.agent import AgentClient
from clients.calendar import CalendarClient
from clients.events import EventsClient
from clients.payments import PaymentsClient
from clients.realtime import RealtimeSubscription
from contracts.agent import LIVE_RUN_STATUSES, RunPurpose, RunStatus, RunView
from contracts.bill_intake import InboundNotice
from contracts.calendar import CalendarItem, CalendarItemStatus
from contracts.inbox import InboxCounts, InboxItem, InboxItemKind, InboxView, PaymentStatus
from contracts.payments import OperationRecord, OperationStatus
from core.money_format import format_money
from modules.inbox.suggestions import NoticeSource, SuggestionSource

RUN_STATUS_LABELS = {
    RunStatus.QUEUED: "En cola",
    RunStatus.RUNNING: "Trabajando en ello",
    RunStatus.COMPLETED: "Listo",
    RunStatus.FAILED: "Falló",
    RunStatus.STOPPED: "Detenido",
}
OPERATION_PAYMENT_STATUS = {
    OperationStatus.PENDING_APPROVAL: PaymentStatus.TO_PAY,
    OperationStatus.APPROVING: PaymentStatus.TO_PAY,
    OperationStatus.EXECUTING: PaymentStatus.TO_PAY,
    OperationStatus.EXECUTED: PaymentStatus.PAID,
    OperationStatus.BLOCKED: PaymentStatus.BLOCKED,
    OperationStatus.REJECTED: PaymentStatus.BLOCKED,
}
ORDER_PAYMENT_STATUS = {
    CalendarItemStatus.AWAITING_PAYMENT: PaymentStatus.TO_PAY,
    CalendarItemStatus.PAID: PaymentStatus.PAID,
}


class InboxService:
    def __init__(
        self,
        agent: AgentClient,
        payments: PaymentsClient,
        events: EventsClient,
        suggestions: SuggestionSource,
        notices: NoticeSource,
        calendar: CalendarClient,
    ) -> None:
        self._agent = agent
        self._calendar = calendar
        self._payments = payments
        self._events = events
        self._suggestions = suggestions
        self._notices = notices

    async def view(self, owner_id: UUID) -> InboxView:
        runs, operations, suggestions, notices, calendar_items = await asyncio.gather(
            self._agent.list_runs(owner_id),
            self._payments.list_operations(owner_id, None),
            self._suggestions.list_open(owner_id),
            self._notices.notices(owner_id),
            self._calendar.items(owner_id),
        )
        pending = [op for op in operations if op.status is OperationStatus.PENDING_APPROVAL]
        # A run waiting for approval shows once: as the approval, which opens the run.
        waiting_runs = {operation.run_id for operation in pending}
        operations_by_id = {operation.id: operation for operation in operations}
        items_by_id = {item.id: item for item in calendar_items}
        items = sorted(
            [
                *map(_approval_item, pending),
                *(
                    _run_item(
                        run,
                        operations_by_id.get(run.operation_id) if run.operation_id else None,
                        items_by_id.get(run.calendar_item_id) if run.calendar_item_id else None,
                    )
                    for run in runs
                    if run.id not in waiting_runs
                ),
                *suggestions,
                *map(_notice_item, notices),
            ],
            key=lambda item: (not item.needs_you, -item.at.timestamp()),
        )
        counts = InboxCounts(
            total=len(items),
            needs_you=sum(item.needs_you for item in items),
            running=sum(run.status in LIVE_RUN_STATUSES for run in runs),
            suggestions=len(suggestions),
        )
        return InboxView(items=items, counts=counts)

    def follow(self, owner_id: UUID) -> RealtimeSubscription:
        return self._events.follow_inbox(owner_id)


def _payment_status(
    run: RunView, operation: OperationRecord | None, item: CalendarItem | None
) -> PaymentStatus | None:
    """A run's payment: a Belo transfer the rules decided, or a Belo order ready to pay."""
    if operation is not None:
        return OPERATION_PAYMENT_STATUS.get(operation.status)
    if item is not None and item.order is not None and item.order.prepared_by_run == run.id:
        return ORDER_PAYMENT_STATUS.get(item.status)
    return None


def _run_item(
    run: RunView, operation: OperationRecord | None, item: CalendarItem | None
) -> InboxItem:
    payment = _payment_status(run, operation, item)
    amount = operation.request.amount if operation else item.amount if item else None
    return InboxItem(
        kind=InboxItemKind.RUN,
        id=run.id,
        run_id=run.id,
        title=run.title or run.instruction,
        subtitle=run.summary or RUN_STATUS_LABELS[run.status],
        status=run.status.value,
        needs_you=payment is PaymentStatus.TO_PAY,
        amount=amount if payment else None,
        payment=payment,
        offers_found=_offers_found(run),
        purpose=run.purpose,
        scheduled=run.calendar_item_id is not None,
        at=run.created_at,
    )


def _offers_found(run: RunView) -> int | None:
    """How many offers a finished research run found; None when the run is not a finished search.

    A research run that ended without recording findings found nothing worth reading.
    """
    if run.purpose is not RunPurpose.RESEARCH or run.status is not RunStatus.COMPLETED:
        return None
    return run.offers_found or 0


def _approval_item(operation: OperationRecord) -> InboxItem:
    request = operation.request
    latest_decision = operation.decisions[-1] if operation.decisions else None
    return InboxItem(
        kind=InboxItemKind.APPROVAL,
        id=operation.id,
        run_id=operation.run_id,
        title=f"{format_money(request.amount)} a {request.counterparty}",
        subtitle=latest_decision.explanation if latest_decision else request.reason,
        status=operation.status.value,
        needs_you=True,
        amount=request.amount,
        payment=PaymentStatus.TO_PAY,
        at=operation.created_at,
    )


def _notice_item(notice: InboundNotice) -> InboxItem:
    return InboxItem(
        kind=InboxItemKind.NOTICE,
        id=notice.id,
        run_id=None,
        title=notice.title,
        subtitle=notice.subtitle,
        status=notice.status,
        needs_you=True,
        link=notice.link,
        at=notice.at,
    )
