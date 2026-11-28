import asyncio
from collections.abc import AsyncIterator, Coroutine
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from langchain_core.messages import AIMessage

from clients.agent import AgentClient
from clients.guardrails import GuardrailsClient
from contracts.agent import RunEventType, RunPurpose
from contracts.calendar import CalendarItemDraft, CalendarItemKind
from core.background import ExecutionRegistry
from core.config import DbSettings, GuardrailsSettings
from core.db import Checkpointers, Pools
from modules.agent import AgentRunLimits, AgentService
from modules.agent.limits import limits_for
from modules.agent.runner import run_execution
from modules.calendar import CalendarRepository
from modules.guardrails import GuardrailsService, PassThroughBackend
from tests.scripted_model import ScriptedChatModel, tool_turn
from tests.test_agent_flow import _dependencies
from tests.test_calendar_service import _service as calendar_service


class AwaitableRegistry(ExecutionRegistry):
    def __init__(self) -> None:
        super().__init__()
        self.spawned: list[asyncio.Task[None]] = []

    def spawn(
        self,
        task_id: UUID,
        execution: Coroutine[object, object, None],
        owner_id: UUID | None = None,
    ) -> asyncio.Task[None]:
        task = super().spawn(task_id, execution, owner_id)
        self.spawned.append(task)
        return task

    async def settle(self) -> None:
        await asyncio.gather(*self.spawned)


@pytest.fixture
async def checkpointers() -> AsyncIterator[Checkpointers]:
    agent_checkpointers = Checkpointers(DbSettings())
    await agent_checkpointers.open()
    yield agent_checkpointers
    await agent_checkpointers.close()


def _reply(text: str) -> ScriptedChatModel:
    return ScriptedChatModel(messages=iter([AIMessage(content=text)]))


def _agent(
    pools: Pools, checkpointers: Checkpointers, model: ScriptedChatModel
) -> tuple[AgentClient, AwaitableRegistry]:
    registry = AwaitableRegistry()
    guardrails = GuardrailsClient(
        GuardrailsService(GuardrailsSettings(backend="pass_through"), PassThroughBackend())
    )
    deps = _dependencies(pools, checkpointers, model)
    return AgentClient(AgentService(deps, guardrails, registry)), registry


async def _research_item(repository: CalendarRepository, owner_id: UUID):
    return await repository.upsert(
        owner_id,
        CalendarItemDraft(
            kind=CalendarItemKind.RESEARCH,
            title="Find promos for McDonald's",
            subject_key="mcdonalds",
            next_run_at=datetime.now(UTC) - timedelta(minutes=1),
            frequency_days=7,
            source="planner",
            fingerprint="research#mcdonalds",
            details={"query": {"merchant": "McDonald's", "banks": ["Banco de Chile"]}},
        ),
    )


async def test_a_chat_run_has_the_chat_purpose(pools: Pools, checkpointers: Checkpointers) -> None:
    agent, _ = _agent(pools, checkpointers, _reply("Done."))
    owner_id = uuid4()
    await _dependencies(pools, checkpointers, _reply("")).repository.create_run(owner_id, "Hi")
    runs = await agent.list_runs(owner_id)
    assert [(run.purpose, run.calendar_item_id) for run in runs] == [(RunPurpose.CHAT, None)]


async def test_run_now_starts_a_research_run_for_the_item(
    pools: Pools, checkpointers: Checkpointers
) -> None:
    agent, registry = _agent(pools, checkpointers, _reply("No offer found."))
    calendar, repository = calendar_service(pools)
    calendar.bind_launcher(agent)
    owner_id = uuid4()
    item = await _research_item(repository, owner_id)
    run_id = await calendar.run_now(owner_id, item.id)
    await registry.settle()
    run = await agent.get_run(owner_id, run_id)
    assert (run.purpose, run.calendar_item_id) == (RunPurpose.RESEARCH, item.id)
    assert "McDonald's" in run.instruction


async def test_a_chat_run_streams_its_tools_and_reads_the_profile(
    pools: Pools, checkpointers: Checkpointers, owner_id: UUID
) -> None:
    model = ScriptedChatModel(
        messages=iter(
            [
                tool_turn(("get_financial_profile", {}), ("list_accounts", {})),
                AIMessage(content="You bank with BCI."),
            ]
        )
    )
    deps = _dependencies(pools, checkpointers, model)
    run = await deps.repository.create_run(owner_id, "Which banks do I use?")
    await run_execution(run.id, owner_id, run.instruction, deps)
    events = await deps.repository.list_events(run.id)
    finished = [e.payload for e in events if e.type is RunEventType.TOOL_FINISHED]
    assert [(tool["tool"], tool["ok"]) for tool in finished] == [
        ("get_financial_profile", True),
        ("list_accounts", True),
    ]
    assert "BCI" in str(finished[0]["summary"])


def test_each_purpose_has_its_limits() -> None:
    chat = AgentRunLimits(run_timeout_s=120, max_tool_calls=15, max_model_calls=15)
    assert limits_for(RunPurpose.RESEARCH, chat).run_timeout_s == 240
    assert limits_for(RunPurpose.BILL_ORDER, chat).max_tool_calls == 12
    assert limits_for(RunPurpose.CHAT, chat) is chat
