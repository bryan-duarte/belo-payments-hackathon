from collections.abc import Coroutine
from uuid import UUID, uuid4

from clients.guardrails import GuardrailsClient
from clients.llm import LlmGatewayClient
from clients.prompts import PromptsClient
from contracts.memory import (
    COUNTERPARTY_MAX_CHARS,
    MEMORY_TEXT_MAX_CHARS,
    DecisionMemoryInput,
    MemoryCreate,
    MemoryDraft,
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
from modules.guardrails.errors import GuardrailRejectionError
from modules.memory.judge import MemoryJudge
from modules.memory.recall import rank_for_request
from modules.memory.repository import MemoryRepository, normalized_text

logger = get_logger(__name__)

NO_NOTE = "(sin nota)"
HUMAN_ACTION_SOURCES = {"approved": MemorySource.APPROVAL, "rejected": MemorySource.REJECTION}


def run_source_text(memory_input: RunMemoryInput) -> str:
    return f"Instrucción del usuario: {memory_input.instruction}\nResultado: {memory_input.outcome}"


def decision_source_text(memory_input: DecisionMemoryInput) -> str:
    return (
        "El asistente le pidió al usuario revisar un pago.\n"
        f"{memory_input.context}\n"
        f"Decisión del usuario: {memory_input.human_action}\n"
        f"Nota del usuario: {memory_input.note or NO_NOTE}"
    )


class MemoryService:
    def __init__(
        self,
        repository: MemoryRepository,
        judge: MemoryJudge,
        guardrails: GuardrailsClient,
        llm: LlmGatewayClient,
        prompts: PromptsClient,
        registry: ExecutionRegistry,
        recall_limit: int,
    ) -> None:
        self._repository = repository
        self._judge = judge
        self._guardrails = guardrails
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
            self.remember(
                memory_input.owner_id,
                MemorySource.RUN,
                memory_input.run_id,
                run_source_text(memory_input),
            ),
        )

    def remember_decision_later(self, memory_input: DecisionMemoryInput) -> None:
        self._spawn(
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

    async def upsert_fact_memory(
        self, owner_id: UUID, source_id: UUID, kind: MemoryKind, text: str, counterparty: str
    ) -> MemoryRecord:
        """Write a reconciled statement directly. No judge: the text is not free user text."""
        draft = MemoryDraft(
            kind=kind,
            text=text[:MEMORY_TEXT_MAX_CHARS],
            counterparty=counterparty[:COUNTERPARTY_MAX_CHARS] or None,
        )
        return await self._repository.upsert_by_source(
            owner_id, MemorySource.STATEMENT, source_id, draft
        )

    async def retire_fact_memory(self, owner_id: UUID, source_id: UUID) -> None:
        await self._repository.deactivate_by_source(owner_id, MemorySource.STATEMENT, source_id)

    async def list_memories(self, owner_id: UUID) -> list[MemoryRecord]:
        return await self._repository.list_for_owner(owner_id)

    async def create_memory(self, owner_id: UUID, memory: MemoryCreate) -> MemoryRecord:
        await self._require_safe_user_text(memory.text, memory.counterparty)
        return await self._repository.create(owner_id, memory, MemorySource.MANUAL)

    async def update_memory(
        self, owner_id: UUID, memory_id: UUID, update: MemoryUpdate
    ) -> MemoryRecord:
        await self._require_safe_user_text(update.text, update.counterparty)
        return await self._repository.update(owner_id, memory_id, update)

    async def delete_memory(self, owner_id: UUID, memory_id: UUID) -> None:
        await self._repository.delete(owner_id, memory_id)

    async def _require_safe_user_text(self, *user_texts: str | None) -> None:
        submitted_text = "\n".join(user_text for user_text in user_texts if user_text)
        if not submitted_text:
            return
        verdict = await self._guardrails.check_content(submitted_text)
        if not verdict.allowed:
            raise GuardrailRejectionError(verdict)

    async def _extract(self, source_text: str, kind: MemoryKind) -> MemoryDrafts:
        system = self._prompts.get_text_prompt(PromptId.MEMORY_EXTRACTOR, kind_hint=kind.value)
        return await self._llm.extract("main", system, source_text, MemoryDrafts)

    def _spawn(self, pipeline: Coroutine[object, object, object]) -> None:
        self._registry.spawn(uuid4(), _never_raise(pipeline))


async def _never_raise(pipeline: Coroutine[object, object, object]) -> None:
    try:
        await pipeline
    except Exception:
        logger.exception("memory_pipeline_failed")
