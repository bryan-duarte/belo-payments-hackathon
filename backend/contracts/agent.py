from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import Field

from contracts._base import ApiModel
from contracts.payments import OperationRecord

TERMINAL_RUN_EVENT = "run_finished"


class StartRunRequest(ApiModel):
    instruction: str = Field(min_length=3, max_length=2000)


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class RunEventType(StrEnum):
    RUN_STARTED = "run_started"
    MEMORIES_RECALLED = "memories_recalled"
    TODOS = "todos"
    THINKING = "thinking"
    TOOL_STARTED = "tool_started"
    TOOL_FINISHED = "tool_finished"
    LLM_CALL = "llm_call"
    OPERATION = "operation"
    AGENT_SUMMARY = "agent_summary"
    LIMIT_EXCEEDED = "limit_exceeded"
    RUN_FINISHED = TERMINAL_RUN_EVENT


class RunEvent(ApiModel):
    seq: int
    run_id: UUID
    type: RunEventType
    payload: dict[str, object]
    at: datetime


class RunView(ApiModel):
    id: UUID
    instruction: str
    status: RunStatus
    summary: str | None
    limit_hit: str | None
    operation_id: UUID | None
    created_at: datetime


class RunDetail(RunView):
    events: list[RunEvent]
    operation: OperationRecord | None
