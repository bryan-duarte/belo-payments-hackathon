"""The five-layer generation run and the financial profile.

Code calculates every number and every identity. The Decisions API answers every
classification. Claude writes only the sentences.
"""

import asyncio
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID, uuid4

from clients.decisions import DecisionsClient
from clients.events import EventsClient
from clients.llm import LlmGatewayClient
from clients.memory import MemoryClient
from clients.prompts import PromptsClient
from clients.statements import StatementsClient
from contracts.events import DomainEvent, DomainEventType
from contracts.financial_memory import (
    FactStatus,
    FinancialEvent,
    FinancialFact,
    FinancialProfile,
    GenerationMode,
    GenerationReport,
    MerchantProfile,
)
from contracts.memory import MemoryKind
from contracts.statements import STANDALONE_INGEST_KEY, BankRef, StatementTransaction
from core.background import ExecutionRegistry
from core.category_labels import category_label
from core.logging_config import get_logger
from modules.financial_memory import normalize
from modules.financial_memory.errors import MemoryGenerationError
from modules.financial_memory.interpret import Interpreter
from modules.financial_memory.memory_text import (
    event_memory_text,
    event_topic,
    measured_statement,
)
from modules.financial_memory.merchant_classifier import MerchantClassifier
from modules.financial_memory.profile import build_profile
from modules.financial_memory.reconcile import (
    EVT_ACQUISITION,
    FactWrite,
    Reconciliation,
    reconcile,
)
from modules.financial_memory.repository import FinancialMemoryRepository
from modules.financial_memory.salience import SalienceScorer
from modules.financial_memory.signals import detect_signals
from modules.financial_memory.types import MEASURED_TRAIT_TYPES, cadence_label, weekday_label

logger = get_logger(__name__)

WINDOW_DAYS = 365
EVENT_TYPES_COVERED_BY_FACTS = frozenset({EVT_ACQUISITION})
RECENT_EVENTS = 20


@dataclass(frozen=True)
class FinancialMemoryDependencies:
    repository: FinancialMemoryRepository
    statements: StatementsClient
    decisions: DecisionsClient
    llm: LlmGatewayClient
    prompts: PromptsClient
    memory: MemoryClient
    events: EventsClient
    registry: ExecutionRegistry


class FinancialMemoryService:
    def __init__(self, dependencies: FinancialMemoryDependencies) -> None:
        self._deps = dependencies
        self._repository = dependencies.repository
        self._classifier = MerchantClassifier(dependencies.decisions)
        self._salience = SalienceScorer(dependencies.decisions)
        self._interpreter = Interpreter(dependencies.llm, dependencies.prompts)
        self._locks: defaultdict[UUID, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def generate(self, owner_id: UUID, mode: GenerationMode) -> GenerationReport:
        """One run per owner at a time. `backfill` treats the window as full."""
        async with self._locks[owner_id]:
            try:
                report = await self._generate(owner_id, mode, date.today())
            except Exception as error:
                logger.exception("memory_generation_failed", mode=mode.value)
                raise MemoryGenerationError(str(error)) from error
        await self._deps.events.publish(
            DomainEvent(
                type=DomainEventType.MEMORY_GENERATED,
                owner_id=owner_id,
                subject_id=None,
                summary=(
                    f"Memoria financiera: {report.facts_new} hechos nuevos, "
                    f"{report.events_new} eventos nuevos"
                ),
                payload=report.model_dump(mode="json"),
            )
        )
        return report

    async def refresh_after_ingest(self, event: DomainEvent) -> None:
        """A flow that ingests statements itself (onboarding, bill intake) generates itself."""
        if event.payload.get(STANDALONE_INGEST_KEY) is not True:
            return
        self._deps.registry.spawn(uuid4(), self._refresh(event.owner_id), owner_id=event.owner_id)

    async def _refresh(self, owner_id: UUID) -> None:
        try:
            await self.generate(owner_id, GenerationMode.DAILY)
        except MemoryGenerationError:
            logger.warning("memory_refresh_failed", owner_id=str(owner_id))

    async def profile(self, owner_id: UUID) -> FinancialProfile:
        rows = await self._rows(owner_id, date.today())
        profiles = await self._repository.merchant_profiles(
            owner_id, sorted({normalize.merchant_key(row.description) for row in rows})
        )
        banks = await self._deps.statements.banks(owner_id)
        return build_profile(
            [BankRef(slug=bank.slug, display_name=bank.display_name) for bank in banks],
            normalize.build_txns(rows, profiles),
            profiles,
            await self._repository.facts(owner_id),
            await self._repository.events(owner_id, RECENT_EVENTS),
        )

    async def facts(self, owner_id: UUID) -> list[FinancialFact]:
        return await self._repository.facts(owner_id)

    async def events(self, owner_id: UUID) -> list[FinancialEvent]:
        return await self._repository.events(owner_id)

    async def _rows(self, owner_id: UUID, today: date) -> list[StatementTransaction]:
        return await self._deps.statements.transactions_since(
            owner_id, today - timedelta(days=WINDOW_DAYS)
        )

    async def _generate(
        self, owner_id: UUID, mode: GenerationMode, today: date
    ) -> GenerationReport:
        rows = await self._rows(owner_id, today)
        profiles, classified = await self._profiles(owner_id, rows)
        txns = normalize.build_txns(rows, profiles)
        facts = await self._repository.facts(owner_id)
        signals = detect_signals(txns, profiles, facts, today)
        plan = reconcile(signals, facts, await self._repository.events(owner_id), mode, today)
        await self._write_prose(plan)
        events_new = await self._repository.insert_events(
            owner_id, [write.draft for write in plan.events]
        )
        stored = await self._repository.upsert_facts(
            owner_id, [write.draft for write in plan.facts]
        )
        await self._bridge(owner_id, stored)
        await self._bridge_events(owner_id)
        report = GenerationReport(
            mode=mode,
            transactions=len(txns),
            merchants_classified=classified,
            facts_new=sum(write.is_new for write in plan.facts),
            facts_updated=sum(not write.is_new for write in plan.facts),
            facts_retired=sum(fact.status is FactStatus.RETIRED for fact in stored),
            events_new=events_new,
        )
        logger.info("memory_generated", **report.model_dump(mode="json"))
        return report

    async def _profiles(
        self, owner_id: UUID, rows: list[StatementTransaction]
    ) -> tuple[dict[str, MerchantProfile], int]:
        """The owner's cached profiles plus one Decisions request per new merchant key."""
        evidence = normalize.merchant_evidence(rows)
        cached = await self._repository.merchant_profiles(
            owner_id, [item.merchant_key for item in evidence]
        )
        missing = [item for item in evidence if item.merchant_key not in cached]
        answers = await self._classifier.classify_many(missing)
        fresh = [profile for profile in answers if profile is not None]
        await self._repository.save_merchant_profiles(owner_id, fresh)
        profiles = {
            item.merchant_key: MerchantProfile.silent_default(item.merchant_key, item.brand_display)
            for item in missing
        }
        profiles |= cached | {profile.merchant_key: profile for profile in fresh}
        return profiles, len(fresh)

    async def _write_prose(self, plan: Reconciliation) -> None:
        """Claude names only what changed. A rerun on the same data calls no model."""
        fact_signals = [
            write.signal
            for write in plan.facts
            if write.needs_prose
            and write.signal is not None
            and write.signal.type not in MEASURED_TRAIT_TYPES
        ]
        event_signals = [w.signal for w in plan.events if w.signal is not None]
        statements, titles, importance = await asyncio.gather(
            self._interpreter.statements(fact_signals),
            self._interpreter.titles(event_signals),
            self._salience.importance_by_signal(event_signals),
        )
        for write in plan.facts:
            if write.signal is not None and write.signal.type in MEASURED_TRAIT_TYPES:
                text = measured_statement(
                    write.signal.type, write.draft.subject_display, write.draft.structured
                )
                write.draft = write.draft.model_copy(update={"statement": text})
                continue
            statement = statements.get(write.signal.signal_id) if write.signal else None
            if statement or not write.draft.statement:
                text = statement or default_statement(write)
                write.draft = write.draft.model_copy(update={"statement": text})
        for event in plan.events:
            if event.signal is None:
                continue
            title, narrative = titles.get(event.signal.signal_id, (event.draft.title, ""))
            event.draft = event.draft.model_copy(
                update={
                    "title": title,
                    "narrative": narrative,
                    "importance": importance[event.signal.signal_id],
                }
            )

    async def _bridge(self, owner_id: UUID, facts: list[FinancialFact]) -> None:
        """An active fact is a memory every agent recalls. A retired fact loses its memory."""
        for fact in facts:
            if fact.status is FactStatus.ACTIVE:
                await self._deps.memory.upsert_fact_memory(
                    owner_id, fact.id, MemoryKind.FACT, fact.statement, fact.subject_display
                )
            elif fact.status is FactStatus.RETIRED:
                await self._deps.memory.retire_fact_memory(owner_id, fact.id)

    async def _bridge_events(self, owner_id: UUID) -> None:
        """Every stored event is an "Evento" memory, keyed by the event id. A first purchase
        is already in its service usage memory, so it is not repeated as an event."""
        for event in await self._repository.events(owner_id):
            if event.event_type in EVENT_TYPES_COVERED_BY_FACTS:
                continue
            await self._deps.memory.upsert_fact_memory(
                owner_id, event.id, MemoryKind.EVENT, event_memory_text(event), event_topic(event)
            )


def default_statement(write: FactWrite) -> str:
    """The fixed text when the model wrote nothing. It always starts with "El usuario"."""
    structured, display = write.draft.structured, write.draft.subject_display
    trait_type = structured.get("trait_type")
    category = category_label(str(structured.get("category") or ""))
    if structured.get("value") is False:
        switched = structured.get("switched_to")
        tail = f" y parece que se cambió a {switched}" if switched else ""
        return f"El usuario ya no compra seguido en {display}{tail}"
    if trait_type is None:
        cadence = cadence_label(structured.get("cadence", "recurrente"))
        if structured.get("direction") == "credit":
            return f"El usuario recibe un ingreso {cadence} de {display}"
        return f"El usuario tiene un cargo {cadence} de {display}"
    spender = "impulsivo" if structured.get("volatility") == "volatile" else "muy estable"
    sharing = "divide gastos" if structured.get("two_way") else "transfiere dinero"
    style = "premium" if structured.get("style") == "premium" else "económicas"
    templates = {
        "trait_merchant_affinity": f"El usuario compra seguido en {display}",
        "trait_category_preference": (
            f"El usuario prefiere {structured.get('preferred_merchant', display)} en {category}"
        ),
        "trait_day_of_week": (
            f"El usuario suele gastar en {category} los "
            f"{weekday_label(structured.get('day_of_week'))}"
        ),
        "trait_ticket_size": f"El usuario suele hacer compras {style} en {category}",
        "trait_volatility": f"El usuario tiene un gasto {spender} en {category}",
        "trait_round_amount": f"El usuario suele gastar montos redondos en {category}",
        "trait_channel": f"El usuario compra principalmente {display}",
        "trait_social_transfer": f"El usuario {sharing} seguido con {display}",
    }
    return templates.get(
        str(trait_type), f"El usuario tiene un patrón de gasto relacionado con {display}"
    )
