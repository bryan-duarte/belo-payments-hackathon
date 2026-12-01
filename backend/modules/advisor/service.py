from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from clients.accounts import AccountsClient
from clients.agent import AgentClient
from clients.auth import AuthClient
from clients.cards import CardsClient
from clients.events import EventsClient
from contracts.advisor import (
    ScanResult,
    ScanTrigger,
    Suggestion,
    SuggestionActionKind,
    SuggestionDraft,
    SuggestionStatus,
)
from contracts.events import DomainEvent, DomainEventType
from contracts.inbox import InboxItem, InboxItemKind
from core.config import AdvisorSettings
from core.logging_config import get_logger
from modules.advisor.detectors import DetectorTuning, ScanContext, run_detectors
from modules.advisor.errors import SuggestionNotFoundError, SuggestionStateError
from modules.advisor.repository import SuggestionsRepository
from modules.advisor.scheduler import AdvisorScheduler

logger = get_logger(__name__)

Clock = Callable[[], datetime]
HISTORY_DAYS = 200
"""Price changes need months of a charge: about six statements, more than the scan window."""


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class AdvisorDependencies:
    repository: SuggestionsRepository
    accounts: AccountsClient
    cards: CardsClient
    agent: AgentClient
    events: EventsClient
    auth: AuthClient


class AdvisorService:
    """The proactive advisor: scans history, stores suggestions, never acts on its own.

    A suggestion only does something when its owner accepts it. Accepting a payment
    suggestion starts a normal agent run, so the rules engine and approvals still apply.
    """

    def __init__(
        self, deps: AdvisorDependencies, settings: AdvisorSettings, clock: Clock = _utc_now
    ) -> None:
        self._deps = deps
        self._settings = settings
        self._clock = clock
        self._tuning = DetectorTuning(upcoming_bill_days=settings.upcoming_bill_days)
        self._scheduler = AdvisorScheduler(settings, self.scan_everyone)

    async def scan(self, owner_id: UUID, trigger: ScanTrigger) -> ScanResult:
        now = self._clock()
        history = await self._deps.accounts.transactions(
            owner_id, max(HISTORY_DAYS, self._settings.window_days)
        )
        window_start = now - timedelta(days=self._settings.window_days)
        transactions = [t for t in history if t.executed_at >= window_start]
        context = ScanContext(
            now=now,
            transactions=transactions,
            history=history,
            balances=await self._deps.accounts.balances(owner_id),
            cards=await self._deps.cards.list_cards(owner_id),
            tuning=self._tuning,
        )
        drafts = _unique(run_detectors(context))
        created = await self._deps.repository.insert_new(owner_id, drafts, trigger)
        for suggestion in created:
            await self._deps.events.publish(_created_event(owner_id, suggestion))
        logger.info(
            "advisor_scan_finished",
            owner_id=str(owner_id),
            trigger=trigger.value,
            transactions=len(transactions),
            found=len(drafts),
            created=len(created),
        )
        return ScanResult(
            trigger=trigger,
            scanned_transactions=len(transactions),
            created=created,
            already_known=len(drafts) - len(created),
        )

    async def scan_everyone(self) -> int:
        """The scheduled job. Returns how many owners were scanned (0 if another replica ran)."""
        async with self._deps.repository.scheduled_scan_lock() as acquired:
            if not acquired:
                logger.info("advisor_scan_skipped_locked")
                return 0
            owner_ids = await self._deps.auth.list_user_ids()
            for owner_id in owner_ids:
                try:
                    await self.scan(owner_id, ScanTrigger.SCHEDULED)
                except Exception:
                    logger.exception("advisor_scan_failed", owner_id=str(owner_id))
            return len(owner_ids)

    async def list_suggestions(
        self, owner_id: UUID, status: SuggestionStatus | None
    ) -> list[Suggestion]:
        return await self._deps.repository.list(owner_id, status)

    async def get(self, owner_id: UUID, suggestion_id: UUID) -> Suggestion:
        suggestion = await self._deps.repository.get(owner_id, suggestion_id)
        if suggestion is None:
            raise SuggestionNotFoundError(str(suggestion_id))
        return suggestion

    async def list_open_inbox_items(self, owner_id: UUID) -> list[InboxItem]:
        """Open suggestions shaped for the inbox (the CER-65 `SuggestionSource` seam)."""
        suggestions = await self._deps.repository.list(owner_id, SuggestionStatus.OPEN)
        return [_inbox_item(suggestion) for suggestion in suggestions]

    async def accept(self, owner_id: UUID, suggestion_id: UUID) -> Suggestion:
        claimed = await self._claim(owner_id, suggestion_id, SuggestionStatus.ACCEPTED)
        try:
            run_id = await self._perform(owner_id, claimed)
        except Exception:
            await self._deps.repository.transition(
                owner_id, suggestion_id, SuggestionStatus.ACCEPTED, SuggestionStatus.OPEN
            )
            raise
        if run_id is None:
            return claimed
        linked = await self._deps.repository.transition(
            owner_id,
            suggestion_id,
            SuggestionStatus.ACCEPTED,
            SuggestionStatus.ACCEPTED,
            run_id=run_id,
        )
        return linked or claimed

    async def dismiss(self, owner_id: UUID, suggestion_id: UUID) -> Suggestion:
        return await self._claim(owner_id, suggestion_id, SuggestionStatus.DISMISSED)

    def start_schedule(self) -> None:
        self._scheduler.start()

    def stop_schedule(self) -> None:
        self._scheduler.stop()

    async def _claim(
        self, owner_id: UUID, suggestion_id: UUID, target: SuggestionStatus
    ) -> Suggestion:
        claimed = await self._deps.repository.transition(
            owner_id, suggestion_id, SuggestionStatus.OPEN, target
        )
        if claimed is not None:
            return claimed
        if await self._deps.repository.get(owner_id, suggestion_id) is None:
            raise SuggestionNotFoundError(str(suggestion_id))
        raise SuggestionStateError(str(suggestion_id))

    async def _perform(self, owner_id: UUID, suggestion: Suggestion) -> UUID | None:
        action = suggestion.action
        if action.kind is SuggestionActionKind.FREEZE_CARD and action.card_id is not None:
            await self._deps.cards.freeze(owner_id, action.card_id)
            return None
        if action.kind is SuggestionActionKind.AGENT_RUN and action.instruction is not None:
            run = await self._deps.agent.start_run(owner_id, action.instruction)
            return run.id
        return None


def _unique(drafts: list[SuggestionDraft]) -> list[SuggestionDraft]:
    by_fingerprint = {draft.fingerprint: draft for draft in reversed(drafts)}
    return [draft for draft in drafts if by_fingerprint.get(draft.fingerprint) is draft]


def _inbox_item(suggestion: Suggestion) -> InboxItem:
    return InboxItem(
        kind=InboxItemKind.SUGGESTION,
        id=suggestion.id,
        run_id=suggestion.run_id,
        title=suggestion.title,
        subtitle=suggestion.insight,
        status=suggestion.severity.value,
        # A suggestion is advice, never an approval: it stays out of "Requiere tu aprobación".
        needs_you=False,
        at=suggestion.created_at,
    )


def _created_event(owner_id: UUID, suggestion: Suggestion) -> DomainEvent:
    return DomainEvent(
        type=DomainEventType.SUGGESTION_CREATED,
        owner_id=owner_id,
        subject_id=suggestion.id,
        summary=suggestion.title,
        payload=suggestion.model_dump(mode="json"),
    )
