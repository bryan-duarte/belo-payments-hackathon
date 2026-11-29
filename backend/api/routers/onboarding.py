from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import StringConstraints

from api.deps import ClientsDep, CurrentUserDep, SettingsDep
from api.routers.agent import SSE_HEADERS
from api.routers.inbox import KEEP_ALIVE_SECONDS
from contracts.onboarding import (
    BANK_NAME_MAX_LENGTH,
    FormAnswer,
    OnboardingMessage,
    OnboardingView,
    UploadOptions,
)
from contracts.statements import MAX_UPLOAD_FILES, StatementUpload

ONBOARDING_MESSAGE_EVENT = "onboarding_message"
DEFAULT_UPLOAD_FILENAME = "statement.pdf"
UPLOAD_READ_MARGIN_BYTES = 1
UNMATCHED_BANKS_DETAIL = "cada archivo necesita su banco"

BankName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=BANK_NAME_MAX_LENGTH)
]
UploadBanks = Annotated[list[BankName], Form(min_length=1, max_length=MAX_UPLOAD_FILES)]
UploadFiles = Annotated[list[UploadFile], Form(min_length=1, max_length=MAX_UPLOAD_FILES)]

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


@onboarding_router.get("/upload-options")
async def upload_options(user: CurrentUserDep, clients: ClientsDep) -> UploadOptions:
    return clients.onboarding.upload_options()


@onboarding_router.post("/uploads")
async def upload_statements(
    user: CurrentUserDep,
    clients: ClientsDep,
    settings: SettingsDep,
    banks: UploadBanks,
    files: UploadFiles,
) -> OnboardingView:
    uploads = await read_uploads(banks, files, settings.onboarding.max_pdf_bytes)
    return await clients.onboarding.upload(user.user_id, uploads)


async def read_uploads(
    banks: list[str], files: list[UploadFile], max_pdf_bytes: int
) -> list[StatementUpload]:
    """`banks[i]` names the bank of `files[i]`."""
    if len(banks) != len(files):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, UNMATCHED_BANKS_DETAIL)
    read_limit = max_pdf_bytes + UPLOAD_READ_MARGIN_BYTES
    return [
        StatementUpload(
            bank_name=bank_name,
            filename=file.filename or DEFAULT_UPLOAD_FILENAME,
            content=await file.read(read_limit),
        )
        for bank_name, file in zip(banks, files, strict=True)
    ]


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
