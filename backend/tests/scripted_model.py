from collections.abc import Sequence
from itertools import count

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import BaseTool

_tool_call_ids = count(1)


class ScriptedChatModel(GenericFakeChatModel):
    disable_streaming: bool = True

    def bind_tools(self, tools: Sequence[BaseTool], **kwargs: object) -> "ScriptedChatModel":
        return self


class ScriptedLlmGateway:
    def __init__(self, model: ScriptedChatModel) -> None:
        self._model = model

    def model(self, kind: str) -> ScriptedChatModel:
        return self._model


def tool_turn(*calls: tuple[str, dict[str, object]]) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[
            {"name": name, "args": args, "id": f"call-{next(_tool_call_ids)}", "type": "tool_call"}
            for name, args in calls
        ],
    )


def payment_script(amount: str, final_reply: str, confidence: float = 0.95) -> ScriptedChatModel:
    turns = [
        tool_turn(("write_todos", {"todos": [{"content": "Pay", "status": "in_progress"}]})),
        tool_turn(("list_accounts", {}), ("get_rules", {})),
        tool_turn(
            (
                "request_payment",
                {
                    "account_id": "usd-main",
                    "counterparty": "Netflix",
                    "amount": amount,
                    "currency": "USD",
                    "reason": "Monthly streaming",
                    "confidence": confidence,
                },
            )
        ),
        AIMessage(content=final_reply),
    ]
    return ScriptedChatModel(messages=iter(turns))
