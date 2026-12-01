import dataclasses
import json
from collections.abc import AsyncIterator
from uuid import UUID

import pytest

from clients.accounts import AccountsClient
from clients.belo_gateway import BeloGatewayClient
from clients.calendar import CalendarClient
from clients.financial_memory import FinancialMemoryClient
from clients.gmail import GmailClient
from clients.guardrails import GuardrailsClient
from clients.memory import MemoryClient
from clients.payments import PaymentsClient
from clients.policy import PolicyClient
from clients.prompts import PromptsClient
from clients.realtime import RealtimeClient
from contracts.agent import RunEventType, RunStatus
from contracts.events import DomainEventType
from contracts.gmail import McpEndpoint
from contracts.memory import MemoryCreate, MemoryKind
from contracts.money import Currency
from contracts.payments import OperationStatus
from core.background import ExecutionRegistry
from core.config import DbSettings, GuardrailsSettings, TavilySettings
from core.db import Checkpointers, Pools
from modules.accounts import AccountsService
from modules.agent import AgentRepository, AgentRunDependencies, AgentRunLimits, RunEventRecorder
from modules.agent.runner import run_execution
from modules.agent.state import RunState
from modules.agent.tools import BeloAgentTools
from modules.belo_gateway import BeloGatewayService, SimulatedBeloBackend
from modules.guardrails import GuardrailsService, PassThroughBackend
from modules.memory import MemoryRepository, MemoryService, OffJudge
from modules.payments import PaymentsRepository, PaymentsService
from modules.policy import PolicyRepository, PolicyService
from modules.prompts import PROMPTS, PromptsService
from modules.realtime import InMemorySseBackend, RealtimeService
from tests.event_recorder import EventRecorder
from tests.fake_statements import statements_client
from tests.scripted_model import ScriptedChatModel, ScriptedLlmGateway, payment_script
from tests.test_calendar_service import FakeFinancialMemory
from tests.test_calendar_service import _service as calendar_service

BELO_CONSOLE_URL = "http://localhost:3000"
TEST_LIMITS = AgentRunLimits(run_timeout_s=30, max_tool_calls=15, max_model_calls=15)


@pytest.fixture
async def checkpointers() -> AsyncIterator[Checkpointers]:
    agent_checkpointers = Checkpointers(DbSettings())
    await agent_checkpointers.open()
    yield agent_checkpointers
    await agent_checkpointers.close()


class DisconnectedGmail:
    async def mcp_session(self, owner_id: UUID) -> McpEndpoint:
        raise RuntimeError("gmail is not connected")


def _dependencies(
    pools: Pools, checkpointers: Checkpointers, model: ScriptedChatModel
) -> AgentRunDependencies:
    sessionmaker = pools.product.sessionmaker
    gateway = BeloGatewayClient(BeloGatewayService(SimulatedBeloBackend(sessionmaker)))
    realtime = RealtimeClient(RealtimeService(InMemorySseBackend()))
    events = EventRecorder(realtime).client
    accounts = AccountsClient(AccountsService(gateway, statements_client()))
    policy = PolicyClient(PolicyService(PolicyRepository(sessionmaker), events))
    payments = PaymentsClient(
        PaymentsService(
            PaymentsRepository(sessionmaker), policy, accounts, gateway, realtime, events
        )
    )
    prompts = PromptsClient(PromptsService(PROMPTS))
    memory = MemoryClient(
        MemoryService(
            MemoryRepository(pools.agent.sessionmaker),
            OffJudge(),
            GuardrailsClient(
                GuardrailsService(GuardrailsSettings(backend="pass_through"), PassThroughBackend())
            ),
            ScriptedLlmGateway(model),
            prompts,
            ExecutionRegistry(),
            recall_limit=8,
        )
    )
    return AgentRunDependencies(
        repository=AgentRepository(sessionmaker),
        realtime=realtime,
        events=events,
        llm=ScriptedLlmGateway(model),
        prompts=prompts,
        payments=payments,
        accounts=accounts,
        policy=policy,
        memory=memory,
        financial_memory=FinancialMemoryClient(FakeFinancialMemory()),  # type: ignore[arg-type]
        calendar=CalendarClient(calendar_service(pools)[0]),
        gmail=GmailClient(DisconnectedGmail()),  # type: ignore[arg-type]
        statements=statements_client(),
        checkpointer=checkpointers.agent,
        limits=TEST_LIMITS,
        tavily=TavilySettings(api_key=None),
        belo_console_url=BELO_CONSOLE_URL,
    )


async def _run(
    deps: AgentRunDependencies, owner_id: UUID, instruction: str
) -> tuple[RunStatus, OperationStatus | None, list[RunEventType]]:
    run = await deps.repository.create_run(owner_id, instruction)
    await run_execution(run.id, owner_id, instruction, deps)
    finished = await deps.repository.get_run(owner_id, run.id)
    operation = (
        await deps.payments.get_operation(owner_id, finished.operation_id)
        if finished.operation_id
        else None
    )
    event_types = [event.type for event in await deps.repository.list_events(run.id)]
    return finished.status, operation.status if operation else None, event_types


async def test_small_payment_run_waits_for_the_user(
    pools: Pools, checkpointers: Checkpointers, owner_id: UUID
) -> None:
    model = payment_script("40.00", "I asked for your approval.")
    deps = _dependencies(pools, checkpointers, model)
    run_status, operation_status, event_types = await _run(deps, owner_id, "Pay 40 USD to Netflix")
    assert run_status is RunStatus.COMPLETED
    assert operation_status is OperationStatus.PENDING_APPROVAL
    assert event_types[0] is RunEventType.RUN_STARTED
    assert event_types[-1] is RunEventType.RUN_FINISHED
    assert {RunEventType.TODOS, RunEventType.OPERATION, RunEventType.AGENT_SUMMARY} <= set(
        event_types
    )


async def test_large_payment_run_waits_for_approval(
    pools: Pools, checkpointers: Checkpointers, owner_id: UUID
) -> None:
    model = payment_script("80.00", "I asked for your approval.")
    deps = _dependencies(pools, checkpointers, model)
    run_status, operation_status, _ = await _run(deps, owner_id, "Pay 80 USD to Netflix")
    assert run_status is RunStatus.COMPLETED
    assert operation_status is OperationStatus.PENDING_APPROVAL


async def test_second_payment_request_is_refused(
    pools: Pools, checkpointers: Checkpointers, owner_id: UUID
) -> None:
    deps = _dependencies(pools, checkpointers, payment_script("1", ""))
    run = await deps.repository.create_run(owner_id, "Pay 10 USD to Netflix")
    state = RunState(owner_id=owner_id, run_id=run.id, instruction=run.instruction)
    tools = BeloAgentTools(state, deps, RunEventRecorder(run.id, deps.repository, deps.realtime))
    payment_args = ("usd-main", "Netflix", "10", Currency.USD, "test", 0.95)
    first = json.loads(await tools.request_payment(*payment_args))
    second = json.loads(await tools.request_payment(*payment_args))
    assert first["status"] == "pending_approval"
    assert second == {"error": "payment_already_requested", "final": True}


async def test_malformed_amount_is_rejected_without_raising(
    pools: Pools, checkpointers: Checkpointers, owner_id: UUID
) -> None:
    deps = _dependencies(pools, checkpointers, payment_script("1", ""))
    run = await deps.repository.create_run(owner_id, "Pay forty USD to Netflix")
    state = RunState(owner_id=owner_id, run_id=run.id, instruction=run.instruction)
    tools = BeloAgentTools(state, deps, RunEventRecorder(run.id, deps.repository, deps.realtime))
    outcome = json.loads(
        await tools.request_payment("usd-main", "Netflix", "forty", Currency.USD, "x", 0.9)
    )
    assert outcome["error"] == "invalid_payment"
    assert state.operation is None


async def test_run_recalls_the_owners_memories(
    pools: Pools, checkpointers: Checkpointers, owner_id: UUID
) -> None:
    deps = _dependencies(pools, checkpointers, payment_script("40.00", "Paid."))
    remembered = await deps.memory.create_memory(
        owner_id,
        MemoryCreate(
            kind=MemoryKind.PREFERENCE,
            text="Is fine paying Netflix monthly.",
            counterparty="Netflix",
        ),
    )
    run = await deps.repository.create_run(owner_id, "Pay 40 USD to Netflix")
    await run_execution(run.id, owner_id, run.instruction, deps)
    events = await deps.repository.list_events(run.id)
    recalled = next(event for event in events if event.type is RunEventType.MEMORIES_RECALLED)
    assert recalled.payload["memories"][0]["id"] == str(remembered.id)


async def test_agent_run_publishes_start_and_finish(
    pools: Pools,
    checkpointers: Checkpointers,
    owner_id: UUID,
) -> None:
    recorder = EventRecorder()
    deps = _dependencies(pools, checkpointers, payment_script("40.00", "I paid Netflix."))
    deps = dataclasses.replace(deps, events=recorder.client)
    await _run(deps, owner_id, "Pay 40 USD to Netflix")
    run_types = [t for t in recorder.types() if t.value.startswith("run.")]
    assert run_types == [DomainEventType.RUN_STARTED, DomainEventType.RUN_COMPLETED]
