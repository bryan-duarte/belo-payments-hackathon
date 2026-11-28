from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Form, UploadFile, status

from api.deps import ClientsDep, CurrentUserDep, SettingsDep
from contracts.statements import BankProfileView, StatementView

BANK_SLUG_MAX_LENGTH = 64
DEFAULT_UPLOAD_FILENAME = "statement.pdf"
UPLOAD_READ_MARGIN_BYTES = 1

statements_router = APIRouter(tags=["statements"])


@statements_router.get("/statements")
async def list_statements(user: CurrentUserDep, clients: ClientsDep) -> list[StatementView]:
    return await clients.statements.list_statements(user.user_id)


@statements_router.get("/banks")
async def list_banks(user: CurrentUserDep, clients: ClientsDep) -> list[BankProfileView]:
    return await clients.statements.banks(user.user_id)


@statements_router.post("/statements/upload", status_code=status.HTTP_202_ACCEPTED)
async def upload_statement(
    user: CurrentUserDep,
    clients: ClientsDep,
    settings: SettingsDep,
    bank_slug: Annotated[str, Form(min_length=1, max_length=BANK_SLUG_MAX_LENGTH)],
    file: UploadFile,
) -> StatementView:
    pdf = await file.read(settings.onboarding.max_pdf_bytes + UPLOAD_READ_MARGIN_BYTES)
    return await clients.statements.upload(
        user.user_id, bank_slug, pdf, file.filename or DEFAULT_UPLOAD_FILENAME
    )


@statements_router.post("/statements/{statement_id}/retry", status_code=status.HTTP_202_ACCEPTED)
async def retry_statement(
    statement_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> StatementView:
    return await clients.statements.retry(user.user_id, statement_id)


@statements_router.delete("/banks/{bank_slug}/password", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bank_password(bank_slug: str, user: CurrentUserDep, clients: ClientsDep) -> None:
    await clients.statements.delete_password(user.user_id, bank_slug)
