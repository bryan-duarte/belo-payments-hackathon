from collections.abc import Coroutine
from uuid import UUID, uuid4

from clients.llm import LlmGatewayClient
from clients.prompts import PromptsClient
from contracts.memory import (
    DecisionMemoryInput,
    MemoryCreate,
    MemoryDrafts,
    MemoryKind,
    MemoryRecord,
    MemorySource,
    MemoryUpdate,
    RunMemoryInput,
)
from contracts.prompts import PromptId
from core.background import ExecutionRegistry
from core.logging_config import get_logger
from modules.memory.judge import MemoryJudge
from modules.memory.recall import rank_for_request
from modules.memory.repository import MemoryRepository, normalized_text

logger = get_logger(__name__)

NO_NOTE = "(no note)"
HUMAN_ACTION_SOURCES = {"approved": MemorySource.APPROVAL, "rejected": MemorySource.REJECTION}


def run_source_text(memory_input: RunMemoryInput) -> str:
    return f"User instruction: {memory_input.instruction}\nOutcome: {memory_input.outcome}"


def decision_source_text(memory_input: DecisionMemoryInput) -> str:
    return (
        "The assistant asked the user to review a payment.\n"
        f"{memory_input.context}\n"
        f"User decision: {memory_input.human_action}\n"
        f"User note: {memory_input.note or NO_NOTE}"
    )


class MemoryService:
    def __init__(
        self,
        repository: MemoryRepository,
        judge: MemoryJudge,
        llm: LlmGatewayClient,
        prompts: PromptsClient,
        registry: ExecutionRegistry,
        recall_limit: int,
    ) -> None:
        self._repository = repository
        self._judge = judge
        self._llm = llm
        self._prompts = prompts
        self._registry = registry
        self._recall_limit = recall_limit

    async def recall(
        self, owner_id: UUID, counterparty: str | None, query: str
    ) -> list[MemoryRecord]:
        active_memories = await self._repository.list_for_owner(owner_id, active_only=True)
        request_text = f"{counterparty or ''} {query}"
        return rank_for_request(active_memories, request_text, self._recall_limit)

    def remember_run_later(self, memory_input: RunMemoryInput) -> None:
        self._spawn(
            memory_input.owner_id,
            self.remember(
                memory_input.owner_id,
                MemorySource.RUN,
                memory_input.run_id,
                run_source_text(memory_input),
            ),
        )

    def remember_decision_later(self, memory_input: DecisionMemoryInput) -> None:
        self._spawn(
            memory_input.owner_id,
            self.remember(
                memory_input.owner_id,
                HUMAN_ACTION_SOURCES[memory_input.human_action],
                memory_input.operation_id,
                decision_source_text(memory_input),
            ),
        )

    async def remember(
        self, owner_id: UUID, source: MemorySource, source_id: UUID, source_text: str
    ) -> list[MemoryRecord]:
        gate = await self._judge.gate(source_text)
        logger.info(
            "memory_gate",
            source=source.value,
            remember=gate.remember,
            worth=gate.worth_probability,
            secret=gate.secret_probability,
        )
        if not gate.remember or gate.kind is None:
            return []
        drafts = await self._extract(source_text, gate.kind)
        known_texts = await self._repository.active_texts(owner_id)
        new_drafts = []
        for draft in drafts.memories:
            draft_key = normalized_text(draft.text)
            if draft_key not in known_texts:
                known_texts.add(draft_key)
                new_drafts.append(draft)
        supported = await self._judge.verify(source_text, [draft.text for draft in new_drafts])
        stored = [
            await self._repository.create(
                owner_id,
                MemoryCreate(kind=draft.kind, text=draft.text, counterparty=draft.counterparty),
                source,
                source_id,
            )
            for draft, is_supported in zip(new_drafts, supported, strict=True)
            if is_supported
        ]
        logger.info(
            "memory_stored",
            source=source.value,
            drafted=len(drafts.memories),
            stored=len(stored),
        )
        return stored

    async def list_memories(self, owner_id: UUID) -> list[MemoryRecord]:
        return await self._repository.list_for_owner(owner_id)

    async def create_memory(self, owner_id: UUID, memory: MemoryCreate) -> MemoryRecord:
        return await self._repository.create(owner_id, memory, MemorySource.MANUAL)

    async def update_memory(
        self, owner_id: UUID, memory_id: UUID, update: MemoryUpdate
    ) -> MemoryRecord:
        return await self._repository.update(owner_id, memory_id, update)

    async def delete_memory(self, owner_id: UUID, memory_id: UUID) -> None:
        await self._repository.delete(owner_id, memory_id)

    async def _extract(self, source_text: str, kind: MemoryKind) -> MemoryDrafts:
        system = self._prompts.get_text_prompt(PromptId.MEMORY_EXTRACTOR, kind_hint=kind.value)
        return await self._llm.extract("main", system, source_text, MemoryDrafts)

    def _spawn(self, owner_id: UUID, pipeline: Coroutine[object, object, object]) -> None:
        self._registry.spawn(uuid4(), _never_raise(pipeline), owner_id=owner_id)


async def _never_raise(pipeline: Coroutine[object, object, object]) -> None:
    try:
        await pipeline
    except Exception:
        logger.exception("memory_pipeline_failed")
