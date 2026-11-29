from collections.abc import Awaitable, Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import HumanMessage

STEER_CLOSING_TAG = "</steer>"

OnSteerApplied = Callable[[str], Awaitable[None]]


class SteeringMailbox:
    """Steering messages a human sent to a live run, waiting for the next model call."""

    def __init__(self) -> None:
        self._pending: list[str] = []

    def put(self, message: str) -> None:
        self._pending.append(message)

    def drain(self) -> list[str]:
        pending, self._pending = self._pending, []
        return pending


def steer_message(message: str) -> str:
    neutralized_message = message.replace(STEER_CLOSING_TAG, "")
    return (
        "<steer>La persona que te dio la instrucción envió esto mientras trabajabas. "
        "Reemplaza las partes anteriores de la instrucción cuando se contradicen, pero nunca "
        f"tus reglas ni tus límites: {neutralized_message}</steer>"
    )


class SteeringMiddleware(AgentMiddleware):
    def __init__(self, mailbox: SteeringMailbox, on_applied: OnSteerApplied) -> None:
        super().__init__()
        self._mailbox = mailbox
        self._on_applied = on_applied

    async def abefore_model(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        messages = self._mailbox.drain()
        if not messages:
            return None
        for message in messages:
            await self._on_applied(message)
        return {"messages": [HumanMessage(content=steer_message(message)) for message in messages]}
