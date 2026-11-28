from uuid import uuid4

from clients.realtime import RealtimeClient
from contracts.agent import RunEventType, RunStatus
from core.db import Pools
from modules.agent import AgentRepository, RunEventRecorder, run_channel
from modules.agent.service import RESTART_SUMMARY
from modules.realtime import InMemorySseBackend, RealtimeService


async def test_recorded_event_is_stored_and_published(pools: Pools) -> None:
    repository = AgentRepository(pools.product.sessionmaker)
    realtime = RealtimeClient(RealtimeService(InMemorySseBackend()))
    run = await repository.create_run(uuid4(), "Pay 40 USD to Netflix")
    subscription = realtime.subscribe(run_channel(run.id))
    await RunEventRecorder(run.id, repository, realtime).tool_started("list_accounts", "call-1")
    published = await anext(subscription)
    stored = await repository.list_events(run.id)
    await subscription.aclose()
    assert [event.type for event in stored] == [RunEventType.TOOL_STARTED]
    assert published.payload["seq"] == stored[0].seq


async def test_sweep_fails_runs_left_running(pools: Pools) -> None:
    repository = AgentRepository(pools.product.sessionmaker)
    owner_id = uuid4()
    run = await repository.create_run(owner_id, "Pay 40 USD to Netflix")
    await repository.mark_running(run.id)
    await repository.fail_unfinished_runs(RESTART_SUMMARY)
    swept = await repository.get_run(owner_id, run.id)
    assert swept.status is RunStatus.FAILED
    assert swept.summary == RESTART_SUMMARY
    assert (await repository.list_events(run.id))[-1].type is RunEventType.RUN_FINISHED
