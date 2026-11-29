import asyncio
from uuid import UUID

from clients.agent import AgentClient
from clients.events import EventsClient
from clients.payments import PaymentsClient
from clients.realtime import RealtimeSubscription
from contracts.agent import LIVE_RUN_STATUSES, RunPurpose, RunStatus, RunView
from contracts.bill_intake import InboundNotice
from contracts.inbox import InboxCounts, InboxItem, InboxItemKind, InboxView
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


class InboxService:
    def __init__(
        self,
        agent: AgentClient,
        payments: PaymentsClient,
        events: EventsClient,
        suggestions: SuggestionSource,
        notices: NoticeSource,
    ) -> None:
        self._agent = agent
        self._payments = payments
        self._events = events
        self._suggestions = suggestions
        self._notices = notices

    async def view(self, owner_id: UUID) -> InboxView:
        runs, pending, suggestions, notices = await asyncio.gather(
            self._agent.list_runs(owner_id),
            self._payments.list_operations(owner_id, OperationStatus.PENDING_APPROVAL),
            self._suggestions.list_open(owner_id),
            self._notices.notices(owner_id),
        )
        items = sorted(
            [
                *map(_approval_item, pending),
                *map(_run_item, runs),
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


def _run_item(run: RunView) -> InboxItem:
    return InboxItem(
        kind=InboxItemKind.RUN,
        id=run.id,
        run_id=run.id,
        title=run.instruction,
        subtitle=run.summary or RUN_STATUS_LABELS[run.status],
        status=run.status.value,
        needs_you=False,
        offers_found=_offers_found(run),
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
