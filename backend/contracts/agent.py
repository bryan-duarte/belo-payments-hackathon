from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import Field

from contracts._base import ApiModel
from contracts.payments import OperationRecord

TERMINAL_RUN_EVENT = "run_finished"


class StartRunRequest(ApiModel):
    instruction: str = Field(min_length=3, max_length=2000)


class StopRunRequest(ApiModel):
    reason: str | None = Field(default=None, max_length=300)


class SteerRunRequest(ApiModel):
    message: str = Field(min_length=2, max_length=1000)


class RunPurpose(StrEnum):
    CHAT = "chat"
    RESEARCH = "research"
    BILL_ORDER = "bill_order"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


LIVE_RUN_STATUSES = frozenset({RunStatus.QUEUED, RunStatus.RUNNING})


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
    STEER_REQUESTED = "steer_requested"
    STEER_APPLIED = "steer_applied"
    RUN_STOPPED = "run_stopped"
    FINDINGS_RECORDED = "findings_recorded"
    BELO_ORDER_PREPARED = "belo_order_prepared"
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
    purpose: RunPurpose = RunPurpose.CHAT
    calendar_item_id: UUID | None = None
    title: str | None = None
    offers_found: int | None = None


class RunDetail(RunView):
    events: list[RunEvent]
    operation: OperationRecord | None


class RunControlAction(StrEnum):
    STOP = "stop"
    STEER = "steer"


class RunControlCommand(ApiModel):
    action: RunControlAction
    actor: str
    message: str | None = None
