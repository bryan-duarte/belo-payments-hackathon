from typing import TYPE_CHECKING

from contracts.auth import AuthConfig, TokenResponse

if TYPE_CHECKING:
    from modules.demo_access.service import DemoAccessService


class DemoAccessClient:
    def __init__(self, service: "DemoAccessService") -> None:
        self._service = service

    def config(self) -> AuthConfig:
        return self._service.config()

    async def enter(self, nickname: str) -> TokenResponse:
        return await self._service.enter(nickname)

    async def enter_demo(self) -> TokenResponse:
        return await self._service.enter_demo()
