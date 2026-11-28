import asyncio
import json
from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from api.deps import ClientsDep, CurrentUserDep
from api.routers.agent import SSE_HEADERS
from clients.realtime import RealtimeSubscription
from contracts.inbox import InboxView

KEEP_ALIVE_SECONDS = 15
INBOX_CHANGED_EVENT = "inbox_changed"

inbox_router = APIRouter(prefix="/inbox", tags=["inbox"])


@inbox_router.get("")
async def view_inbox(user: CurrentUserDep, clients: ClientsDep) -> InboxView:
    return await clients.inbox.view(user.user_id)


@inbox_router.get("/events")
async def stream_inbox(user: CurrentUserDep, clients: ClientsDep) -> StreamingResponse:
    subscription = clients.inbox.follow(user.user_id)
    return StreamingResponse(
        _inbox_frames(subscription), media_type="text/event-stream", headers=SSE_HEADERS
    )


async def _inbox_frames(subscription: RealtimeSubscription) -> AsyncIterator[str]:
    try:
        yield ": connected\n\n"
        while True:
            try:
                event = await asyncio.wait_for(anext(subscription), KEEP_ALIVE_SECONDS)
            except TimeoutError:
                yield ": keep-alive\n\n"
                continue
            yield f"event: {INBOX_CHANGED_EVENT}\ndata: {json.dumps(event.payload)}\n\n"
    finally:
        await subscription.aclose()
