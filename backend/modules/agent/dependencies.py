from dataclasses import dataclass

from langgraph.checkpoint.base import BaseCheckpointSaver

from clients.accounts import AccountsClient
from clients.events import EventsClient
from clients.financial_memory import FinancialMemoryClient
from clients.llm import LlmGatewayClient
from clients.memory import MemoryClient
from clients.payments import PaymentsClient
from clients.policy import PolicyClient
from clients.prompts import PromptsClient
from clients.realtime import RealtimeClient
from modules.agent.limits import AgentRunLimits
from modules.agent.repository import AgentRepository


@dataclass(frozen=True)
class AgentRunDependencies:
    repository: AgentRepository
    realtime: RealtimeClient
    events: EventsClient
    llm: LlmGatewayClient
    prompts: PromptsClient
    payments: PaymentsClient
    accounts: AccountsClient
    policy: PolicyClient
    memory: MemoryClient
    financial_memory: FinancialMemoryClient
    checkpointer: BaseCheckpointSaver | None
    limits: AgentRunLimits
