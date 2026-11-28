from dataclasses import dataclass
from uuid import UUID

from contracts.payments import OperationRecord


@dataclass
class RunState:
    owner_id: UUID
    run_id: UUID
    instruction: str
    operation: OperationRecord | None = None
