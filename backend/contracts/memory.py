from datetime import datetime
from typing import Literal
from uuid import UUID

from contracts._base import StrictModel

HumanAction = Literal["approved", "rejected"]


class DecisionMemoryInput(StrictModel):
    owner_id: UUID
    operation_id: UUID
    counterparty: str
    human_action: HumanAction
    note: str
    decided_at: datetime


class MemoryPrecedent(StrictModel):
    memory_id: str
    situation: str
    human_action: HumanAction
    lesson: str
    decided_at: datetime | None
