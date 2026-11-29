import asyncio
from uuid import UUID, uuid4

import pytest

from clients.decisions import DecisionsClient
from clients.financial_memory import FinancialMemoryClient
from clients.guardrails import GuardrailsClient
from clients.llm import LlmGatewayClient
from clients.memory import MemoryClient
from clients.prompts import PromptsClient
from clients.statements import StatementsClient
from contracts.events import DomainEventType
from contracts.financial_memory import GenerationMode
from contracts.statements import StatementSource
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
from tests.fake_statement_pipeline import StatementPipeline, build_pipeline
from tests.financial_fixtures import NETFLIX, FakeDecisions
from tests.statement_pdfs import blank_pdf

POLL_ATTEMPTS = 100
POLL_INTERVAL_SECONDS = 0.05
MEMORY_RECALL_LIMIT = 5


@pytest.fixture
def pipeline(pools: Pools) -> StatementPipeline:
    return build_pipeline(pools)


@pytest.fixture
def financial_memory(pools: Pools, pipeline: StatementPipeline) -> FinancialMemoryClient:
    prompts = PromptsClient(PromptsService(PROMPTS))
    registry = ExecutionRegistry()
    memory = MemoryClient(
        MemoryService(
            MemoryRepository(pools.agent.sessionmaker),
            OffJudge(),
            GuardrailsClient(
                GuardrailsService(GuardrailsSettings(backend="pass_through"), PassThroughBackend())
            ),
            LlmGatewayClient(pipeline.llm),  # type: ignore[arg-type]
            prompts,
            registry,
            MEMORY_RECALL_LIMIT,
        )
    )
    client = FinancialMemoryClient(
        FinancialMemoryService(
            FinancialMemoryDependencies(
                repository=FinancialMemoryRepository(pools.agent.sessionmaker),
                statements=StatementsClient(pipeline.service),
                decisions=DecisionsClient(FakeDecisions({"netflix": NETFLIX})),  # type: ignore[arg-type]
                llm=LlmGatewayClient(pipeline.llm),  # type: ignore[arg-type]
                prompts=prompts,
                memory=memory,
                events=pipeline.events.client,
                registry=registry,
            )
        )
    )
    pipeline.events.client.subscribe(
        "financial_memory",
        client.refresh_after_ingest,
        frozenset({DomainEventType.STATEMENT_INGESTED}),
    )
    return client


async def _memory_generated(pipeline: StatementPipeline) -> list[str]:
    for _attempt in range(POLL_ATTEMPTS):
        modes = [
            str(event.payload["mode"])
            for event in pipeline.events.published
            if event.type is DomainEventType.MEMORY_GENERATED
        ]
        if modes:
            return modes
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
    raise AssertionError("financial memory was not generated")


async def _bank(pipeline: StatementPipeline) -> UUID:
    owner_id = uuid4()
    await pipeline.service.ensure_banks(owner_id, ["BCI"])
    return owner_id


async def test_an_uploaded_statement_refreshes_the_financial_profile(
    pipeline: StatementPipeline, financial_memory: FinancialMemoryClient
) -> None:
    owner_id = await _bank(pipeline)

    await pipeline.service.upload(owner_id, "bci", blank_pdf(), "oct.pdf")

    assert await _memory_generated(pipeline) == ["daily"]
    profile = await financial_memory.profile(owner_id)
    categories = {
        merchant.subject_key: merchant.spend_category for merchant in profile.top_merchants
    }
    assert categories["netflix"] == "streaming"


async def test_a_flow_that_generates_itself_gets_only_its_own_generation(
    pipeline: StatementPipeline, financial_memory: FinancialMemoryClient
) -> None:
    owner_id = await _bank(pipeline)
    await pipeline.service.ingest_bytes(
        owner_id, "bci", blank_pdf(), "oct.pdf", StatementSource.UPLOAD
    )

    await financial_memory.generate(owner_id, GenerationMode.BACKFILL)

    assert await _memory_generated(pipeline) == ["backfill"]
