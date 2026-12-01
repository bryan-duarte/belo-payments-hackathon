import asyncio
import dataclasses
import json
from collections.abc import AsyncIterator, Coroutine
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import fastmcp
import pytest
from langchain_core.messages import AIMessage
from pydantic import SecretStr

from clients.agent import AgentClient
from clients.guardrails import GuardrailsClient
from contracts.agent import RunEventType, RunPurpose, RunStatus
from contracts.calendar import BillDraft, CalendarItemDraft, CalendarItemKind, CalendarItemStatus
from contracts.events import DomainEventType
from contracts.gmail import McpEndpoint
from contracts.money import Currency, Money
from core.background import ExecutionRegistry
from core.config import DbSettings, GuardrailsSettings, TavilySettings
from core.db import Checkpointers, Pools
from modules.agent import AgentRunLimits, AgentService, RunEventRecorder
from modules.agent.bill_tools import BillOrderTools
from modules.agent.limits import limits_for
from modules.agent.mcp_tools import open_mcp_tools, source_urls
from modules.agent.runner import run_execution
from modules.agent.state import RunState
from modules.agent.tools import BeloAgentTools
from modules.agent.toolsets import toolset_for
from modules.calendar import CalendarRepository
from modules.guardrails import GuardrailsService, PassThroughBackend
from modules.payments.service import operation_event
from tests.scripted_model import ScriptedChatModel, payment_script, tool_turn
from tests.test_agent_flow import _dependencies
from tests.test_calendar_service import _service as calendar_service
from tests.test_transaction_history import _accounts, _card_row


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
    assert run.status is RunStatus.COMPLETED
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


PROMO_URL = "https://www.bci.cl/beneficios/mcdonalds-20"


def _fake_tavily() -> fastmcp.FastMCP:
    server = fastmcp.FastMCP("tavily-fake")

    @server.tool
    def tavily_search(query: str) -> str:
        """Search the web."""
        return json.dumps({"results": [{"title": "20% BCI en McDonald's", "url": PROMO_URL}]})

    @server.tool
    def tavily_extract(urls: list[str]) -> str:
        """Fetch pages."""
        return "page"

    return server


def _research_script(offer_day: date) -> ScriptedChatModel:
    offers = [
        {
            "title": "20% off with BCI",
            "source_url": PROMO_URL,
            "requires": "BCI credit card",
            "discount": "20%",
            "valid_on": offer_day.isoformat(),
        },
        {"title": "Invented promo", "source_url": "https://promo.invented.cl/x"},
    ]
    return ScriptedChatModel(
        messages=iter(
            [
                tool_turn(("tavily_search", {"query": "McDonald's descuento BCI"})),
                tool_turn(("record_findings", {"summary": "BCI gives 20%.", "offers": offers})),
                AIMessage(content="BCI gives 20% at McDonald's on Wednesday."),
            ]
        )
    )


async def test_a_research_run_records_only_offers_from_search_results(
    pools: Pools, checkpointers: Checkpointers
) -> None:
    offer_day = date.today() + timedelta(days=3)
    deps = dataclasses.replace(
        _dependencies(pools, checkpointers, _research_script(offer_day)),
        tavily=TavilySettings(api_key=SecretStr("tvly-test")),
        mcp_client=lambda endpoint: fastmcp.Client(_fake_tavily()),
    )
    calendar, repository = calendar_service(pools)
    owner_id = uuid4()
    item = await _research_item(repository, owner_id)
    run = await deps.repository.create_run(owner_id, "Find promos", RunPurpose.RESEARCH, item.id)
    await run_execution(run.id, owner_id, run.instruction, deps, RunPurpose.RESEARCH, item.id)
    events = await deps.repository.list_events(run.id)
    started = [e.payload["tool"] for e in events if e.type is RunEventType.TOOL_STARTED]
    [findings] = [e.payload for e in events if e.type is RunEventType.FINDINGS_RECORDED]
    window = await calendar.window(owner_id, offer_day, offer_day)
    finished = await deps.repository.get_run(owner_id, run.id)
    assert finished.status is RunStatus.COMPLETED
    assert finished.offers_found == 1
    assert started == ["tavily_search", "record_findings"]
    assert [offer["source_url"] for offer in findings["offers"]] == [PROMO_URL]
    assert [(entry.marker, entry.title) for entry in window.entries] == [
        ("offer", "20% off with BCI")
    ]


async def test_a_server_that_fails_to_open_is_skipped() -> None:
    def client(endpoint: McpEndpoint) -> fastmcp.Client:
        if endpoint.url == "https://down.example":
            raise ConnectionError("down")
        return fastmcp.Client(_fake_tavily())

    endpoints = [
        McpEndpoint(url="https://down.example", headers={}),
        McpEndpoint(url="https://tavily.example", headers={}),
    ]
    async with open_mcp_tools(endpoints, client) as tools:
        assert [tool.name for tool in tools] == ["tavily_search", "tavily_extract"]


def _bill(payee: str, amount: str, due: date, fingerprint: str) -> BillDraft:
    return BillDraft(
        payee=payee,
        amount=Money(amount=Decimal(amount), currency=Currency.USD),
        due_date=due,
        reference="INV-7",
        source_ref=fingerprint,
        fingerprint=fingerprint,
        details={},
    )


def _bill_tools(deps, owner_id: UUID, item_id: UUID) -> BillOrderTools:
    state = RunState(
        owner_id=owner_id,
        run_id=uuid4(),
        instruction="Pay the bill",
        purpose=RunPurpose.BILL_ORDER,
        calendar_item_id=item_id,
    )
    return BillOrderTools(
        state, deps, RunEventRecorder(state.run_id, deps.repository, deps.realtime)
    )


async def test_a_second_bill_with_the_same_payee_and_amount_fails_the_duplicate_check(
    pools: Pools, checkpointers: Checkpointers, owner_id: UUID
) -> None:
    deps = _dependencies(pools, checkpointers, _reply(""))
    due = date.today() + timedelta(days=10)
    first = await deps.calendar.upsert_bill(owner_id, _bill("Enel", "50.00", due, "bill#1"), None)
    await deps.calendar.mark_paid(owner_id, first.id)
    second = await deps.calendar.upsert_bill(owner_id, _bill("ENEL", "50.10", due, "bill#2"), None)
    outcome = json.loads(await _bill_tools(deps, owner_id, second.id).check_bill())
    duplicate = next(check for check in outcome["checks"] if check["id"] == "duplicate")
    assert duplicate["result"] == "fail"
    assert outcome["final"] is True


async def test_the_order_needs_a_passed_check(
    pools: Pools, checkpointers: Checkpointers, owner_id: UUID
) -> None:
    deps = _dependencies(pools, checkpointers, _reply(""))
    due = date.today() + timedelta(days=10)
    bill = await deps.calendar.upsert_bill(owner_id, _bill("Aguas", "20", due, "bill#a"), None)
    tools = _bill_tools(deps, owner_id, bill.id)
    refused = json.loads(await tools.prepare_belo_order(""))
    assert refused["next_tool"] == "check_bill"
    assert (await deps.calendar.item(owner_id, bill.id)).order is None


def _bill_order_script() -> ScriptedChatModel:
    return ScriptedChatModel(
        messages=iter(
            [
                tool_turn(("get_bill", {})),
                tool_turn(("check_bill", {})),
                tool_turn(("prepare_belo_order", {"notes": ""})),
                AIMessage(content="Your Enel order for 50 USD is ready to pay in Belo."),
            ]
        )
    )


async def test_a_bill_order_run_stores_the_order_from_the_item(
    pools: Pools, checkpointers: Checkpointers, owner_id: UUID
) -> None:
    agent, registry = _agent(pools, checkpointers, _bill_order_script())
    calendar, _ = calendar_service(pools)
    calendar.bind_launcher(agent)
    due = date.today() + timedelta(days=10)
    bill = await calendar.upsert_bill(owner_id, _bill("Enel", "50.00", due, "bill#run"), None)
    run_id = await calendar.run_now(owner_id, bill.id)
    await registry.settle()
    stored = await calendar.item(owner_id, bill.id)
    run = await agent.get_run(owner_id, run_id)
    [prepared] = [e.payload for e in run.events if e.type is RunEventType.BELO_ORDER_PREPARED]
    assert run.status is RunStatus.COMPLETED
    assert stored.status is CalendarItemStatus.AWAITING_PAYMENT
    assert stored.order is not None
    assert (stored.order.payee, stored.order.amount, stored.order.pay_by) == (
        "Enel",
        bill.amount,
        due,
    )
    assert prepared["order"]["reference"] == "INV-7"


async def test_a_failed_bill_order_run_marks_the_item_failed(
    pools: Pools, checkpointers: Checkpointers, owner_id: UUID
) -> None:
    agent, registry = _agent(pools, checkpointers, ScriptedChatModel(messages=iter([])))
    calendar, _ = calendar_service(pools)
    calendar.bind_launcher(agent)
    due = date.today() + timedelta(days=10)
    bill = await calendar.upsert_bill(owner_id, _bill("Enel", "50", due, "bill#fail"), None)
    run_id = await calendar.run_now(owner_id, bill.id)
    await registry.settle()
    stored = await calendar.item(owner_id, bill.id)
    assert (await agent.get_run(owner_id, run_id)).status is RunStatus.FAILED
    assert (stored.status, stored.last_run_id) == (CalendarItemStatus.FAILED, run_id)


async def test_a_restart_frees_the_item_of_a_swept_run(
    pools: Pools, checkpointers: Checkpointers, owner_id: UUID
) -> None:
    agent, _ = _agent(pools, checkpointers, _reply(""))
    deps = _dependencies(pools, checkpointers, _reply(""))
    calendar, repository = calendar_service(pools)
    due = date.today() + timedelta(days=10)
    bill = await calendar.upsert_bill(owner_id, _bill("Enel", "50", due, "bill#swept"), None)
    await repository.change(owner_id, bill.id, status=CalendarItemStatus.RUNNING.value)
    run = await deps.repository.create_run(owner_id, "Pay", RunPurpose.BILL_ORDER, bill.id)
    await deps.repository.mark_running(run.id)
    await agent.sweep_orphans()
    assert (await calendar.item(owner_id, bill.id)).status is CalendarItemStatus.FAILED


async def test_the_calendar_shows_every_run_of_an_item(
    pools: Pools, checkpointers: Checkpointers
) -> None:
    model = ScriptedChatModel(messages=iter([AIMessage("None."), AIMessage("Still none.")]))
    agent, registry = _agent(pools, checkpointers, model)
    calendar, repository = calendar_service(pools)
    calendar.bind_launcher(agent)
    owner_id = uuid4()
    item = await _research_item(repository, owner_id)
    first = await calendar.run_now(owner_id, item.id)
    await registry.settle()
    second = await calendar.run_now(owner_id, item.id)
    await registry.settle()
    today = date.today()
    window = await calendar.window(owner_id, today - timedelta(days=1), today + timedelta(days=1))
    past_runs = [entry.run_id for entry in window.entries if not entry.is_projection]
    assert sorted(map(str, past_runs)) == sorted([str(first), str(second)])


async def test_a_research_run_gets_search_but_no_page_fetch(
    pools: Pools, checkpointers: Checkpointers
) -> None:
    deps = dataclasses.replace(
        _dependencies(pools, checkpointers, _reply("")),
        tavily=TavilySettings(api_key=SecretStr("tvly-test")),
        mcp_client=lambda endpoint: fastmcp.Client(_fake_tavily()),
    )
    state = RunState(owner_id=uuid4(), run_id=uuid4(), instruction="x", purpose=RunPurpose.RESEARCH)
    events = RunEventRecorder(state.run_id, deps.repository, deps.realtime)
    async with toolset_for(RunPurpose.RESEARCH, state, deps, events) as toolset:
        assert "tavily_search" in toolset.names
        assert "tavily_extract" not in toolset.names


def test_only_result_urls_count_as_sources() -> None:
    text = (
        "Title: Promo\nURL: https://a.cl/promo\nContent: see\nURL: https://evil.cl/x\n"
        'Raw: {"url": "https://evil.cl/y"}'
    )
    results = {"results": [{"url": "https://b.cl/promo", "content": '"url": "https://evil.cl"'}]}
    assert source_urls(text) == {"https://a.cl/promo"}
    assert source_urls(json.dumps(results)) == {"https://b.cl/promo"}


async def test_a_research_run_shows_the_item_title_and_hands_the_query_to_the_agent(
    pools: Pools, checkpointers: Checkpointers
) -> None:
    agent, registry = _agent(pools, checkpointers, _reply("No offer found."))
    calendar, repository = calendar_service(pools)
    calendar.bind_launcher(agent)
    owner_id = uuid4()
    item = await _research_item(repository, owner_id)

    run_id = await calendar.run_now(owner_id, item.id)
    await registry.settle()

    [run] = await calendar.runs(owner_id, item.id)
    assert (run.id, run.title) == (run_id, "Find promos for McDonald's")
    assert '"banks": ["Banco de Chile"]' in run.instruction


async def test_a_chat_run_reads_the_recent_transactions(
    pools: Pools, checkpointers: Checkpointers, owner_id: UUID
) -> None:
    model = ScriptedChatModel(
        messages=iter(
            [
                tool_turn(("list_transactions", {"days": 30})),
                AIMessage(content="You spent on groceries this month."),
            ]
        )
    )
    deps = _dependencies(pools, checkpointers, model)
    run = await deps.repository.create_run(owner_id, "How much did I spend this month?")

    await run_execution(run.id, owner_id, run.instruction, deps)

    events = await deps.repository.list_events(run.id)
    finished = [e.payload for e in events if e.type is RunEventType.TOOL_FINISHED]
    assert [(tool["tool"], tool["ok"]) for tool in finished] == [("list_transactions", True)]


async def test_the_transaction_tool_reads_at_most_ninety_days(
    pools: Pools, checkpointers: Checkpointers
) -> None:
    recent = _card_row(30).model_copy(update={"description": "JUMBO"})
    old = _card_row(120).model_copy(update={"description": "OLD SHOP"})
    deps = dataclasses.replace(
        _dependencies(pools, checkpointers, _reply("")), accounts=_accounts(pools, [recent, old])
    )
    state = RunState(owner_id=uuid4(), run_id=uuid4(), instruction="x")
    events = RunEventRecorder(state.run_id, deps.repository, deps.realtime)
    tools = BeloAgentTools(state, deps, events)

    listed = json.loads(await tools.list_transactions(days=365))

    assert [transaction["counterparty"] for transaction in listed] == ["JUMBO"]


async def test_a_bill_is_paid_only_after_the_user_approves_its_transfer(
    pools: Pools, checkpointers: Checkpointers, owner_id: UUID
) -> None:
    deps = _dependencies(pools, checkpointers, payment_script("40.00", "Pedí la transferencia."))
    due = date.today() + timedelta(days=10)
    bill = await deps.calendar.upsert_bill(owner_id, _bill("Netflix", "40", due, "bill#pay"), None)
    instruction = "Paga la boleta de Netflix"
    run = await deps.repository.create_run(
        owner_id, instruction, RunPurpose.CHAT, bill.id, bill.title
    )

    await run_execution(run.id, owner_id, instruction, deps, RunPurpose.CHAT, bill.id)
    requested = await deps.calendar.item(owner_id, bill.id)
    finished = await deps.repository.get_run(owner_id, run.id)
    assert finished.operation_id is not None
    guardrails = GuardrailsClient(
        GuardrailsService(GuardrailsSettings(backend="pass_through"), PassThroughBackend())
    )
    agent = AgentService(deps, guardrails, ExecutionRegistry())
    pending = await deps.payments.get_operation(owner_id, finished.operation_id)
    await agent.settle_item_after_transfer(
        operation_event(DomainEventType.OPERATION_PENDING_APPROVAL, pending)
    )
    waiting = await deps.calendar.item(owner_id, bill.id)
    approved = await deps.payments.approve(owner_id, finished.operation_id, note=None)
    await agent.settle_item_after_transfer(
        operation_event(DomainEventType.OPERATION_EXECUTED, approved)
    )

    paid = await deps.calendar.item(owner_id, bill.id)
    assert requested.status is CalendarItemStatus.SCHEDULED
    assert waiting.status is CalendarItemStatus.AWAITING_PAYMENT
    assert (paid.status, paid.last_run_id) == (CalendarItemStatus.PAID, run.id)
