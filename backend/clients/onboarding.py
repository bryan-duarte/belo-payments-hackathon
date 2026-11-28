from typing import TYPE_CHECKING
from uuid import UUID

from contracts.onboarding import FormAnswer, OnboardingUpload, OnboardingView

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

    async def upload(
        self, owner_id: UUID, bank_name: str, files: list[OnboardingUpload]
    ) -> OnboardingView:
        return await self._service.upload(owner_id, bank_name, files)

    async def retry(self, owner_id: UUID) -> OnboardingView:
        return await self._service.retry(owner_id)
