import asyncio
from dataclasses import dataclass, field
from uuid import UUID

from contracts.payments import OperationRecord
from modules.agent.steering import SteeringMailbox


@dataclass(frozen=True)
class StopRequest:
    actor: str
    reason: str | None


@dataclass
class RunState:
    owner_id: UUID
    run_id: UUID
    instruction: str
    operation: OperationRecord | None = None
    steering: SteeringMailbox = field(default_factory=SteeringMailbox)
    payment_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    stop_request: StopRequest | None = None
    is_finishing: bool = False
