import asyncio
from uuid import UUID

from pydantic import SecretStr

from clients.agent import AgentClient
from clients.guardrails import GuardrailsClient
from contracts.events import DomainEvent, DomainEventType
from contracts.inbox import InboxItemKind, PaymentStatus
from core.background import ExecutionRegistry
from core.config import GuardrailsSettings
from core.db import Checkpointers, Pools
from modules.agent import AgentRunDependencies, AgentService
from modules.guardrails import GuardrailsService, PassThroughBackend
from modules.inbox import InboxService, NoNotices, NoSuggestions
from tests.scripted_model import payment_script
from tests.test_agent_flow import _dependencies, _run, checkpointers  # noqa: F401

EVENT_TIMEOUT_SECONDS = 5


def _inbox(deps: AgentRunDependencies) -> InboxService:
    guardrails = GuardrailsClient(
        GuardrailsService(
            GuardrailsSettings(enforce=False, openai_api_key=SecretStr("x")), PassThroughBackend()
        )
    )
    agent = AgentClient(AgentService(deps, guardrails, ExecutionRegistry()))
    return InboxService(
        agent, deps.payments, deps.events, NoSuggestions(), NoNotices(), deps.calendar
    )


async def test_a_pending_payment_shows_once_as_an_approval_to_pay(
    pools: Pools,
    checkpointers: Checkpointers,  # noqa: F811
    owner_id: UUID,
) -> None:
    deps = _dependencies(pools, checkpointers, payment_script("80.00", "I asked for approval."))
    await _run(deps, owner_id, "Pay 80 USD to Netflix")
    inbox = await _inbox(deps).view(owner_id)
    (approval,) = inbox.items
    assert approval.kind is InboxItemKind.APPROVAL
    assert approval.needs_you
    assert approval.payment is PaymentStatus.TO_PAY
    assert approval.title == "80,00 USD a Netflix"
    assert approval.run_id is not None
    assert inbox.counts.needs_you == 1
    assert inbox.counts.total == 1


async def test_follow_receives_the_owners_domain_events(
    pools: Pools,
    checkpointers: Checkpointers,  # noqa: F811
    owner_id: UUID,
) -> None:
    deps = _dependencies(pools, checkpointers, payment_script("1", ""))
    subscription = _inbox(deps).follow(owner_id)
    try:
        await deps.events.publish(
            DomainEvent(
                type=DomainEventType.RUN_STARTED,
                owner_id=owner_id,
                subject_id=None,
                summary="Pay 1 USD",
            )
        )
        received = await asyncio.wait_for(anext(subscription), EVENT_TIMEOUT_SECONDS)
        assert received.payload["type"] == DomainEventType.RUN_STARTED.value
    finally:
        await subscription.aclose()
