import asyncio
from time import monotonic
from uuid import UUID

from clients.realtime import RealtimeClient
from contracts.agent import RunEvent, RunEventType, RunStatus
from contracts.calendar import BeloOrder, Offer
from contracts.memory import MemoryRecord
from contracts.payments import OperationRecord
from contracts.realtime import RealtimeEvent
from modules.agent.repository import AgentRepository

TOOL_SUMMARY_MAX_CHARS = 1000
AGENT_SUMMARY_MAX_CHARS = 2000
THINKING_FLUSH_SECONDS = 0.4


def run_channel(run_id: UUID) -> str:
    return f"run:{run_id}"


def control_channel(run_id: UUID) -> str:
    return f"control:run:{run_id}"


class RunEventRecorder:
    def __init__(self, run_id: UUID, repository: AgentRepository, realtime: RealtimeClient) -> None:
        self._run_id = run_id
        self._repository = repository
        self._realtime = realtime
        self._ordering_lock = asyncio.Lock()

    async def run_started(self, instruction: str) -> None:
        await self._record(RunEventType.RUN_STARTED, {"instruction": instruction})

    async def memories_recalled(self, memories: list[MemoryRecord]) -> None:
        await self._record(
            RunEventType.MEMORIES_RECALLED,
            {
                "memories": [
                    {
                        "id": str(memory.id),
                        "kind": memory.kind.value,
                        "text": memory.text,
                        "counterparty": memory.counterparty,
                    }
                    for memory in memories
                ]
            },
        )

    async def todos(self, todos: list[dict[str, object]]) -> None:
        await self._record(RunEventType.TODOS, {"todos": todos})

    async def thinking(self, text: str) -> None:
        await self._record(RunEventType.THINKING, {"text": text})

    async def tool_started(self, tool: str, call_id: str) -> None:
        await self._record(RunEventType.TOOL_STARTED, {"tool": tool, "call_id": call_id})

    async def tool_finished(
        self, tool: str, call_id: str, output_text: str, ok: bool, duration_ms: int
    ) -> None:
        await self._record(
            RunEventType.TOOL_FINISHED,
            {
                "tool": tool,
                "call_id": call_id,
                "ok": ok,
                "duration_ms": duration_ms,
                "summary": output_text[:TOOL_SUMMARY_MAX_CHARS],
            },
        )

    async def llm_call(
        self, model: str, input_tokens: int, output_tokens: int, duration_ms: int
    ) -> None:
        await self._record(
            RunEventType.LLM_CALL,
            {
                "model": model,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "duration_ms": duration_ms,
            },
        )

    async def operation(self, operation: OperationRecord) -> None:
        await self._record(RunEventType.OPERATION, {"operation": operation.model_dump(mode="json")})

    async def findings_recorded(self, summary: str, offers: list[Offer]) -> None:
        await self._record(
            RunEventType.FINDINGS_RECORDED,
            {
                "summary": summary[:AGENT_SUMMARY_MAX_CHARS],
                "offers": [offer.model_dump(mode="json") for offer in offers],
            },
        )

    async def belo_order_prepared(
        self, item_id: UUID, order: BeloOrder, checks: list[dict[str, str]]
    ) -> None:
        await self._record(
            RunEventType.BELO_ORDER_PREPARED,
            {"item_id": str(item_id), "order": order.model_dump(mode="json"), "checks": checks},
        )

    async def agent_summary(self, text: str) -> None:
        await self._record(RunEventType.AGENT_SUMMARY, {"text": text[:AGENT_SUMMARY_MAX_CHARS]})

    async def limit_exceeded(self, limit: str, threshold: float) -> None:
        await self._record(RunEventType.LIMIT_EXCEEDED, {"limit": limit, "threshold": threshold})

    async def steer_requested(self, message: str, actor: str) -> None:
        await self._record(RunEventType.STEER_REQUESTED, {"message": message, "actor": actor})

    async def steer_applied(self, message: str) -> None:
        await self._record(RunEventType.STEER_APPLIED, {"message": message})

    async def run_stopped(self, actor: str, reason: str | None) -> None:
        await self._record(RunEventType.RUN_STOPPED, {"actor": actor, "reason": reason})

    async def run_finished(self, status: RunStatus, summary: str) -> None:
        await self._record(RunEventType.RUN_FINISHED, {"status": status.value, "summary": summary})

    async def _record(self, event_type: RunEventType, payload: dict[str, object]) -> RunEvent:
        async with self._ordering_lock:
            return await self._store_and_publish(event_type, payload)

    async def _store_and_publish(
        self, event_type: RunEventType, payload: dict[str, object]
    ) -> RunEvent:
        stored_event = await self._repository.insert_event(self._run_id, event_type, payload)
        await self._realtime.publish(
            RealtimeEvent(
                channel=run_channel(self._run_id),
                type=event_type.value,
                payload=stored_event.model_dump(mode="json"),
                at=stored_event.at,
            )
        )
        return stored_event


class ThinkingBuffer:
    def __init__(
        self, recorder: RunEventRecorder, flush_interval_seconds: float = THINKING_FLUSH_SECONDS
    ) -> None:
        self._recorder = recorder
        self._flush_interval_seconds = flush_interval_seconds
        self._pending_text = ""
        self._last_flush_at = monotonic()

    async def add(self, text: str) -> None:
        self._pending_text += text
        is_flush_due = monotonic() - self._last_flush_at >= self._flush_interval_seconds
        if is_flush_due:
            await self.flush()

    async def flush(self) -> None:
        self._last_flush_at = monotonic()
        if not self._pending_text.strip():
            self._pending_text = ""
            return
        pending_text, self._pending_text = self._pending_text, ""
        await self._recorder.thinking(pending_text)
