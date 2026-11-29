from datetime import date
from decimal import Decimal
from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Form, Query, Response, UploadFile, status

from api.deps import ClientsDep, CurrentUserDep, SettingsDep
from api.routers.onboarding import UploadBanks, UploadFiles, read_uploads
from contracts.belo import TransactionDirection
from contracts.money import Currency
from contracts.statements import (
    BankPasswordAnswer,
    BankProfileView,
    StatementDetail,
    StatementUploadReceipt,
    StatementView,
    TransactionQuery,
    TransactionSearch,
    TransactionSource,
)

BANK_SLUG_MAX_LENGTH = 64
DEFAULT_UPLOAD_FILENAME = "statement.pdf"
SEARCH_TEXT_MAX_LENGTH = 120
DEFAULT_PAGE_SIZE = 500
MAX_PAGE_SIZE = 1000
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


@statements_router.post("/statements/uploads", status_code=status.HTTP_202_ACCEPTED)
async def upload_statements(
    user: CurrentUserDep,
    clients: ClientsDep,
    settings: SettingsDep,
    banks: UploadBanks,
    files: UploadFiles,
) -> StatementUploadReceipt:
    """PDFs for several banks at once. They are read in the background, then memories refresh."""
    uploads = await read_uploads(banks, files, settings.onboarding.max_pdf_bytes)
    return await clients.onboarding.upload_statements(user.user_id, uploads)


@statements_router.post("/banks/{bank_slug}/password", status_code=status.HTTP_202_ACCEPTED)
async def unlock_bank(
    bank_slug: str, answer: BankPasswordAnswer, user: CurrentUserDep, clients: ClientsDep
) -> list[StatementView]:
    return await clients.onboarding.unlock_bank(user.user_id, bank_slug, answer.password)


@statements_router.post("/statements/{statement_id}/retry", status_code=status.HTTP_202_ACCEPTED)
async def retry_statement(
    statement_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> StatementView:
    return await clients.statements.retry(user.user_id, statement_id)


@statements_router.delete("/banks/{bank_slug}/password", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bank_password(bank_slug: str, user: CurrentUserDep, clients: ClientsDep) -> None:
    await clients.statements.delete_password(user.user_id, bank_slug)


@statements_router.get("/statements/{statement_id}")
async def get_statement(
    statement_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> StatementDetail:
    return await clients.statements.statement_detail(user.user_id, statement_id)


@statements_router.get("/statements/{statement_id}/pdf")
async def get_statement_pdf(
    statement_id: UUID, user: CurrentUserDep, clients: ClientsDep
) -> Response:
    pdf = await clients.statements.statement_pdf(user.user_id, statement_id)
    return Response(
        content=pdf.content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(pdf.filename)}",
            "Cache-Control": "no-store",
            "X-Pdf-Locked": "true" if pdf.is_locked else "false",
        },
    )


@statements_router.get("/transactions")
async def search_transactions(
    user: CurrentUserDep,
    clients: ClientsDep,
    since: date | None = None,
    until: date | None = None,
    text: Annotated[str | None, Query(max_length=SEARCH_TEXT_MAX_LENGTH)] = None,
    source: TransactionSource | None = None,
    direction: TransactionDirection | None = None,
    bank_slug: str | None = None,
    currency: Currency | None = None,
    min_amount: Decimal | None = None,
    max_amount: Decimal | None = None,
    statement_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
) -> TransactionSearch:
    """The user's history from every source. Belo movements are synced in first."""
    await clients.accounts.sync_belo_history(user.user_id)
    query = TransactionQuery(
        since=since,
        until=until,
        text=text or None,
        source=source,
        direction=direction,
        bank_slug=bank_slug,
        currency=currency,
        min_amount=min_amount,
        max_amount=max_amount,
        statement_id=statement_id,
        limit=limit,
    )
    return await clients.statements.search_transactions(user.user_id, query)
