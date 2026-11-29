import json
import time
from datetime import date, timedelta
from uuid import UUID, uuid4

from clients.decisions import DecisionsClient
from clients.guardrails import GuardrailsClient
from clients.llm import LlmGatewayClient
from clients.memory import MemoryClient
from clients.prompts import PromptsClient
from contracts.events import DomainEventType
from contracts.financial_memory import (
    EventTitleDraft,
    EventTitleDrafts,
    FactStatementDraft,
    FactStatementDrafts,
    GenerationMode,
)
from contracts.memory import MemoryKind, MemorySource
from contracts.statements import BankProfileView, StatementTransaction
from core.background import ExecutionRegistry
from core.config import GuardrailsSettings
from core.db import Pools
from modules.financial_memory import (
    FinancialMemoryDependencies,
    FinancialMemoryRepository,
    FinancialMemoryService,
)
from modules.guardrails import GuardrailsService, PassThroughBackend
from modules.memory import MemoryRepository, MemoryService, OffJudge
from modules.prompts import PROMPTS, PromptsService
from tests.event_recorder import EventRecorder
from tests.financial_fixtures import EMPLOYER, MCDONALDS, NETFLIX, FakeDecisions, row

TODAY = date.today()


def _months_ago(months: int, day: int) -> date:
    month_index = TODAY.year * 12 + TODAY.month - 1 - months
    return date(month_index // 12, month_index % 12 + 1, day)


def _rows(extra_merchants: int = 0) -> list[StatementTransaction]:
    rows = [row("NETFLIX.COM", 7990, _months_ago(months, 3)) for months in (1, 2, 3, 4)]
    rows += [
        row("REMUNERACION ACME SPA", 1_500_000, _months_ago(months, 25), direction="credit")
        for months in (1, 2, 3, 4)
    ]
    rows += [
        row("MCDONALDS LAS CONDES 0234", 6500, TODAY - timedelta(days=days))
        for days in (3, 8, 13, 18, 23)
    ]
    rows += [
        row(
            f"TIENDA NUMERO {chr(65 + n // 26)}{chr(65 + n % 26)}",
            12_000,
            TODAY - timedelta(days=n % 170),
        )
        for n in range(extra_merchants)
    ]
    return rows


class FakeStatements:
    def __init__(self, rows: list[StatementTransaction]) -> None:
        self.rows = rows

    async def transactions_since(self, owner_id: UUID, since: date) -> list[StatementTransaction]:
        return [item for item in self.rows if item.posted_at >= since]

    async def banks(self, owner_id: UUID) -> list[BankProfileView]:
        return [
            BankProfileView(slug="bci", display_name="BCI", has_password=False, password_hint=None)
        ]


class EchoLlm:
    """Writes one sentence per signal it receives, like a well-behaved model."""

    def __init__(self) -> None:
        self.calls = 0

    async def extract(self, model_kind, system, user_content, schema):
        self.calls += 1
        signals = json.loads(user_content.removeprefix("<signals>").removesuffix("</signals>"))
        if schema is FactStatementDrafts:
            return FactStatementDrafts(
                statements=[
                    FactStatementDraft(
                        signal_id=s["signal_id"],
                        statement=f"El usuario tiene un hábito con {s['subject']}",
                    )
                    for s in signals
                ]
            )
        return EventTitleDrafts(
            events=[
                EventTitleDraft(signal_id=s["signal_id"], title="Something happened")
                for s in signals
            ]
        )


def _service(
    pools: Pools, rows, llm: EchoLlm, recorder: EventRecorder
) -> tuple[FinancialMemoryService, MemoryClient]:
    prompts = PromptsClient(PromptsService(PROMPTS))
    memory = MemoryClient(
        MemoryService(
            MemoryRepository(pools.agent.sessionmaker),
            OffJudge(),
            GuardrailsClient(
                GuardrailsService(GuardrailsSettings(backend="pass_through"), PassThroughBackend())
            ),
            llm,
            prompts,
            ExecutionRegistry(),
            5,  # type: ignore[arg-type]
        )
    )
    decisions = FakeDecisions(
        {"netflix_com": NETFLIX, "mcdonalds": MCDONALDS, "remuneracion_acme_spa": EMPLOYER}
    )
    service = FinancialMemoryService(
        FinancialMemoryDependencies(
            repository=FinancialMemoryRepository(pools.agent.sessionmaker),
            statements=FakeStatements(rows),  # type: ignore[arg-type]
            decisions=DecisionsClient(decisions),  # type: ignore[arg-type]
            llm=LlmGatewayClient(llm),  # type: ignore[arg-type]
            prompts=prompts,
            memory=memory,
            events=recorder.client,
            registry=ExecutionRegistry(),
        )
    )
    return service, memory


async def test_backfill_builds_facts_memories_and_the_profile(pools: Pools) -> None:
    owner_id, llm, recorder = uuid4(), EchoLlm(), EventRecorder()
    service, memory = _service(pools, _rows(), llm, recorder)

    report = await service.generate(owner_id, GenerationMode.BACKFILL)

    assert report.facts_new > 0
    facts = await service.facts(owner_id)
    assert all(fact.statement.startswith("El usuario") for fact in facts)
    assert {"commitment#netflix_com", "merchant_affinity#buys_at_mcdonalds"} <= {
        fact.fact_key for fact in facts
    }
    memories = await memory.list_memories(owner_id)
    active = [fact for fact in facts if fact.status == "active"]
    fact_memories = [m for m in memories if m.kind is not MemoryKind.EVENT]
    assert {m.source_id for m in fact_memories if m.source is MemorySource.STATEMENT} == {
        fact.id for fact in active
    }
    assert DomainEventType.MEMORY_GENERATED in recorder.types()

    profile = await service.profile(owner_id)
    [netflix] = profile.subscriptions
    assert netflix.display == "Netflix" and netflix.expected_next.day == 3
    assert profile.salary_day == 25
    assert profile.cards == ["1234"]
    assert "mcdonalds" in {merchant.subject_key for merchant in profile.top_merchants}


async def test_a_second_daily_run_on_the_same_data_changes_nothing(pools: Pools) -> None:
    owner_id, llm = uuid4(), EchoLlm()
    service, _ = _service(pools, _rows(), llm, EventRecorder())
    await service.generate(owner_id, GenerationMode.BACKFILL)
    await service.generate(owner_id, GenerationMode.DAILY)
    before = {fact.fact_key: fact.version for fact in await service.facts(owner_id)}
    calls = llm.calls

    report = await service.generate(owner_id, GenerationMode.DAILY)

    assert (report.facts_new, report.facts_updated, report.events_new) == (0, 0, 0)
    assert {fact.fact_key: fact.version for fact in await service.facts(owner_id)} == before
    assert llm.calls == calls


async def test_a_backfill_with_150_merchants_is_fast(pools: Pools) -> None:
    service, _ = _service(pools, _rows(extra_merchants=150), EchoLlm(), EventRecorder())
    started = time.monotonic()
    report = await service.generate(uuid4(), GenerationMode.BACKFILL)
    assert time.monotonic() - started < 60
    assert report.transactions == 163


async def test_events_become_event_memories_except_first_purchases(pools: Pools) -> None:
    owner_id = uuid4()
    rows = [*_rows(), row("OCT INT LTD", 2_961.55, TODAY - timedelta(days=40), "credit", "USD")]
    service, memory = _service(pools, rows, EchoLlm(), EventRecorder())

    await service.generate(owner_id, GenerationMode.BACKFILL)

    events = await service.events(owner_id)
    event_memories = [m for m in await memory.list_memories(owner_id) if m.kind is MemoryKind.EVENT]
    shown_ids = {event.id for event in events if event.event_type != "acquisition"}
    assert shown_ids and {m.source_id for m in event_memories} == shown_ids
    assert all(m.source is MemorySource.STATEMENT for m in event_memories)
