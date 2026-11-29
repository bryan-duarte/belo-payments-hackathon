from typing import TYPE_CHECKING
from uuid import UUID

from contracts.belo import BeloConnectionState, BeloConnectResult, BeloConnectStart

if TYPE_CHECKING:
    from modules.belo_gateway.connection_service import BeloConnectionService


class BeloConnectionClient:
    def __init__(self, service: "BeloConnectionService") -> None:
        self._service = service

    async def start_connect(self, owner_id: UUID, operate: bool = False) -> BeloConnectStart:
        return await self._service.start_connect(owner_id, operate)

    async def finish_connect(
        self, state: str, code: str | None, error: str | None, issuer: str | None
    ) -> BeloConnectResult:
        return await self._service.finish_connect(state, code, error, issuer)

    async def connect_demo(self, owner_id: UUID, operate: bool) -> BeloConnectionState:
        return await self._service.connect_demo(owner_id, operate)

    async def status(self, owner_id: UUID) -> BeloConnectionState:
        return await self._service.status(owner_id)

    async def disconnect(self, owner_id: UUID) -> None:
        await self._service.disconnect(owner_id)

    async def sweep_expired_states(self) -> int:
        return await self._service.sweep_expired_states()
