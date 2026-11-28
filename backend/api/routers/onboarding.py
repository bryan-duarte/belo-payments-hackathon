from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Form, Query, UploadFile
from fastapi.responses import StreamingResponse

from api.deps import ClientsDep, CurrentUserDep, SettingsDep
from api.routers.agent import SSE_HEADERS
from api.routers.inbox import KEEP_ALIVE_SECONDS
from contracts.onboarding import (
    BANK_NAME_MAX_LENGTH,
    FormAnswer,
    OnboardingMessage,
    OnboardingUpload,
    OnboardingView,
)

ONBOARDING_MESSAGE_EVENT = "onboarding_message"
DEFAULT_UPLOAD_FILENAME = "statement.pdf"
UPLOAD_READ_MARGIN_BYTES = 1
MAX_UPLOAD_FILES = 12

onboarding_router = APIRouter(prefix="/onboarding", tags=["onboarding"])


@onboarding_router.get("")
async def view_onboarding(user: CurrentUserDep, clients: ClientsDep) -> OnboardingView:
    return await clients.onboarding.view(user.user_id)


@onboarding_router.post("/start")
async def start_onboarding(user: CurrentUserDep, clients: ClientsDep) -> OnboardingView:
    return await clients.onboarding.start(user.user_id)


@onboarding_router.post("/forms/{form_id}")
async def answer_form(
    form_id: UUID, answer: FormAnswer, user: CurrentUserDep, clients: ClientsDep
) -> OnboardingView:
    return await clients.onboarding.answer(user.user_id, form_id, answer)


@onboarding_router.post("/uploads")
async def upload_statements(
    user: CurrentUserDep,
    clients: ClientsDep,
    settings: SettingsDep,
    bank_slug: Annotated[str, Form(min_length=1, max_length=BANK_NAME_MAX_LENGTH)],
    files: Annotated[list[UploadFile], Form(max_length=MAX_UPLOAD_FILES)],
) -> OnboardingView:
    read_limit = settings.onboarding.max_pdf_bytes + UPLOAD_READ_MARGIN_BYTES
    uploads = [
        OnboardingUpload(
            filename=file.filename or DEFAULT_UPLOAD_FILENAME, content=await file.read(read_limit)
        )
        for file in files
    ]
    return await clients.onboarding.upload(user.user_id, bank_slug, uploads)


@onboarding_router.post("/retry")
async def retry_onboarding(user: CurrentUserDep, clients: ClientsDep) -> OnboardingView:
    return await clients.onboarding.retry(user.user_id)


@onboarding_router.get("/events")
async def stream_onboarding(
    user: CurrentUserDep,
    clients: ClientsDep,
    since: Annotated[int, Query(ge=0)] = 0,
) -> StreamingResponse:
    messages = await clients.onboarding.follow(user.user_id, since, KEEP_ALIVE_SECONDS)
    return StreamingResponse(
        _onboarding_frames(messages), media_type="text/event-stream", headers=SSE_HEADERS
    )


async def _onboarding_frames(
    messages: AsyncIterator[OnboardingMessage | None],
) -> AsyncIterator[str]:
    yield ": connected\n\n"
    async for message in messages:
        if message is None:
            yield ": keep-alive\n\n"
            continue
        yield f"event: {ONBOARDING_MESSAGE_EVENT}\ndata: {message.model_dump_json()}\n\n"
