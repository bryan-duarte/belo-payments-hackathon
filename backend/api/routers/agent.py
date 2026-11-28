from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, status
from fastapi.responses import StreamingResponse

from api.deps import ClientsDep, CurrentUserDep
from contracts.agent import (
    RunDetail,
    RunEvent,
    RunView,
    StartRunRequest,
    SteerRunRequest,
    StopRunRequest,
)
from contracts.auth import CurrentUser

SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}

agent_router = APIRouter(prefix="/agent/runs", tags=["agent"])


@agent_router.post("", status_code=status.HTTP_202_ACCEPTED)
async def start_run(body: StartRunRequest, user: CurrentUserDep, clients: ClientsDep) -> RunView:
    return await clients.agent.start_run(user.user_id, body.instruction)


@agent_router.get("")
async def list_runs(user: CurrentUserDep, clients: ClientsDep) -> list[RunView]:
    return await clients.agent.list_runs(user.user_id)


@agent_router.get("/{run_id}")
async def get_run(run_id: UUID, user: CurrentUserDep, clients: ClientsDep) -> RunDetail:
    return await clients.agent.get_run(user.user_id, run_id)


@agent_router.post("/{run_id}/stop", status_code=status.HTTP_202_ACCEPTED)
async def stop_run(
    run_id: UUID, body: StopRunRequest, user: CurrentUserDep, clients: ClientsDep
) -> RunView:
    return await clients.agent.stop_run(user.user_id, run_id, _actor(user), body.reason)


@agent_router.post("/{run_id}/steer", status_code=status.HTTP_202_ACCEPTED)
async def steer_run(
    run_id: UUID, body: SteerRunRequest, user: CurrentUserDep, clients: ClientsDep
) -> RunView:
    return await clients.agent.steer_run(user.user_id, run_id, _actor(user), body.message)


@agent_router.get("/{run_id}/events")
async def stream_events(
    run_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> StreamingResponse:
    run_events = await clients.agent.open_event_stream(user.user_id, run_id)
    return StreamingResponse(
        _server_sent_events(run_events), media_type="text/event-stream", headers=SSE_HEADERS
    )


async def _server_sent_events(run_events: AsyncIterator[RunEvent]) -> AsyncIterator[str]:
    async for run_event in run_events:
        yield f"event: {run_event.type}\ndata: {run_event.model_dump_json()}\n\n"


def _actor(user: CurrentUser) -> str:
    return f"@{user.nickname}" if user.nickname else user.email
