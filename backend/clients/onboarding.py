from collections.abc import AsyncIterator
from typing import TYPE_CHECKING
from uuid import UUID

from pydantic import SecretStr

from contracts.onboarding import FormAnswer, OnboardingMessage, OnboardingView, UploadOptions
from contracts.statements import StatementUpload, StatementUploadReceipt, StatementView

if TYPE_CHECKING:
    from modules.onboarding.service import OnboardingService


class OnboardingClient:
    def __init__(self, service: "OnboardingService") -> None:
        self._service = service

    async def start(self, owner_id: UUID) -> OnboardingView:
        return await self._service.start(owner_id)

    async def view(self, owner_id: UUID) -> OnboardingView:
        return await self._service.view(owner_id)

    async def answer(self, owner_id: UUID, form_id: UUID, answer: FormAnswer) -> OnboardingView:
        return await self._service.answer(owner_id, form_id, answer)

    async def upload(self, owner_id: UUID, uploads: list[StatementUpload]) -> OnboardingView:
        return await self._service.upload(owner_id, uploads)

    def upload_options(self) -> UploadOptions:
        return self._service.upload_options()

    async def upload_statements(
        self, owner_id: UUID, uploads: list[StatementUpload]
    ) -> StatementUploadReceipt:
        return await self._service.statement_uploads.upload(owner_id, uploads)

    async def unlock_bank(
        self, owner_id: UUID, bank_slug: str, password: SecretStr
    ) -> list[StatementView]:
        return await self._service.statement_uploads.unlock(owner_id, bank_slug, password)

    async def retry(self, owner_id: UUID) -> OnboardingView:
        return await self._service.retry(owner_id)

    async def follow(
        self, owner_id: UUID, since_seq: int, keep_alive_s: float
    ) -> AsyncIterator[OnboardingMessage | None]:
        return await self._service.follow(owner_id, since_seq, keep_alive_s)

    async def sweep_interrupted(self) -> int:
        return await self._service.sweep_interrupted()
