from dataclasses import dataclass
from typing import Protocol

from openai import AsyncOpenAI, OpenAIError
from openai.types.decision import Answer
from openai.types.decision_create_params import InputUnionMember1, Question

from contracts.memory import MemoryKind
from core.config import MemorySettings
from core.logging_config import get_logger

logger = get_logger(__name__)

WORTH_REMEMBERING = "worth_remembering"
MEMORY_KIND = "memory_kind"
CONTAINS_SECRET = "contains_secret"
NO_MEMORY_KIND = "none"
VERIFY_PREFIX = "draft_"

SOURCE_CONTEXT = (
    "The user message below is a record from Belo Agent, an assistant that manages one "
    "person's money (payments, cards, balances). It shows what the user asked, what the "
    "assistant or the user decided, and any note the user wrote. Judge only what the user "
    "said or did."
)

GATE_QUESTIONS: tuple[Question, ...] = (
    {
        "type": "predicate",
        "name": WORTH_REMEMBERING,
        "instructions": "The record shows a lasting preference of the user, a stable fact "
        "about the user or one of their counterparties, or a correction of the assistant, "
        "that should change how future money requests are handled. A one-off request with no "
        "lasting signal is false. Routine approvals with no note are usually false unless the "
        "user clearly accepted something the rules flagged as unusual.",
    },
    {
        "type": "choice",
        "name": MEMORY_KIND,
        "instructions": "What kind of lasting information about the user does the record hold?",
        "choices": [
            {"value": MemoryKind.PREFERENCE.value, "description": "How the user wants things done"},
            {
                "value": MemoryKind.FACT.value,
                "description": "A stable fact about the user or a counterparty",
            },
            {
                "value": MemoryKind.FEEDBACK.value,
                "description": "The user corrects or judges what the assistant did",
            },
            {"value": NO_MEMORY_KIND, "description": "Nothing lasting"},
        ],
    },
    {
        "type": "predicate",
        "name": CONTAINS_SECRET,
        "instructions": "The record contains a card number, password, PIN, one-time code, "
        "security answer or any other credential.",
    },
)


@dataclass(frozen=True)
class GateResult:
    remember: bool
    kind: MemoryKind | None
    worth_probability: float
    secret_probability: float


SKIP = GateResult(remember=False, kind=None, worth_probability=0.0, secret_probability=1.0)


class MemoryJudge(Protocol):
    async def gate(self, source_text: str) -> GateResult: ...

    async def verify(self, source_text: str, drafts: list[str]) -> list[bool]: ...


class OffJudge:
    async def gate(self, source_text: str) -> GateResult:
        return SKIP

    async def verify(self, source_text: str, drafts: list[str]) -> list[bool]:
        return [False] * len(drafts)


class OpenAIDecisionsJudge:
    def __init__(
        self,
        client: AsyncOpenAI,
        model: str,
        remember_threshold: float,
        secret_threshold: float,
        verify_threshold: float,
    ) -> None:
        self._client = client
        self._model = model
        self._remember_threshold = remember_threshold
        self._secret_threshold = secret_threshold
        self._verify_threshold = verify_threshold

    @classmethod
    def from_settings(cls, settings: MemorySettings, api_key: str) -> "OpenAIDecisionsJudge":
        return cls(
            AsyncOpenAI(api_key=api_key),
            settings.model,
            settings.remember_threshold,
            settings.secret_threshold,
            settings.verify_threshold,
        )

    async def gate(self, source_text: str) -> GateResult:
        answers = await self._ask(source_text, list(GATE_QUESTIONS))
        if answers is None:
            return SKIP
        by_name = {answer.name: answer for answer in answers}
        worth = _probability(by_name.get(WORTH_REMEMBERING), default=0.0)
        secret = _probability(by_name.get(CONTAINS_SECRET), default=1.0)
        kind = _kind(by_name.get(MEMORY_KIND))
        remember = (
            worth >= self._remember_threshold
            and secret < self._secret_threshold
            and kind is not None
        )
        return GateResult(
            remember=remember, kind=kind, worth_probability=worth, secret_probability=secret
        )

    async def verify(self, source_text: str, drafts: list[str]) -> list[bool]:
        if not drafts:
            return []
        questions: list[Question] = [
            {
                "type": "predicate",
                "name": f"{VERIFY_PREFIX}{index}",
                "instructions": "The record directly supports this statement about the user, "
                "and it describes something lasting rather than a one-off request. "
                f"Statement: «{draft}»",
            }
            for index, draft in enumerate(drafts)
        ]
        answers = await self._ask(source_text, questions)
        if answers is None:
            return [False] * len(drafts)
        by_name = {answer.name: answer for answer in answers}
        return [
            _probability(by_name.get(f"{VERIFY_PREFIX}{index}"), default=0.0)
            >= self._verify_threshold
            for index in range(len(drafts))
        ]

    async def _ask(self, source_text: str, questions: list[Question]) -> list[Answer] | None:
        source: list[InputUnionMember1] = [
            {"type": "message", "role": "developer", "content": SOURCE_CONTEXT},
            {"type": "message", "role": "user", "content": source_text},
        ]
        try:
            decision = await self._client.decisions.create(
                model=self._model, input=source, questions=questions
            )
        except OpenAIError:
            logger.exception("memory_judge_failed")
            return None
        return decision.answers


def _probability(answer: Answer | None, default: float) -> float:
    if answer is None or answer.type != "predicate":
        return default
    return answer.probability


def _kind(answer: Answer | None) -> MemoryKind | None:
    if answer is None or answer.type != "choice" or answer.choice == NO_MEMORY_KIND:
        return None
    try:
        return MemoryKind(answer.choice)
    except ValueError:
        return None
