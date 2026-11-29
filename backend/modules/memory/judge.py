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
    "El mensaje de abajo es un registro de Belo Agent, un asistente que administra el dinero "
    "de una persona (pagos, tarjetas, saldos). Muestra lo que pidió el usuario, lo que "
    "decidieron el asistente o el usuario, y cualquier nota que el usuario escribió. Juzga solo "
    "lo que el usuario dijo o hizo."
)

GATE_QUESTIONS: tuple[Question, ...] = (
    {
        "type": "predicate",
        "name": WORTH_REMEMBERING,
        "instructions": "El registro muestra una preferencia duradera del usuario, un hecho "
        "estable sobre el usuario o una de sus contrapartes, o una corrección al asistente, que "
        "debería cambiar cómo se manejan las próximas solicitudes de dinero. Una solicitud "
        "puntual sin una señal duradera es falso. Las aprobaciones de rutina sin nota suelen ser "
        "falso, salvo que el usuario haya aceptado claramente algo que las reglas marcaron como "
        "inusual.",
    },
    {
        "type": "choice",
        "name": MEMORY_KIND,
        "instructions": "¿Qué tipo de información duradera sobre el usuario contiene el registro?",
        "choices": [
            {
                "value": MemoryKind.PREFERENCE.value,
                "description": "Cómo quiere el usuario que se hagan las cosas",
            },
            {
                "value": MemoryKind.FACT.value,
                "description": "Un hecho estable sobre el usuario o una contraparte",
            },
            {
                "value": MemoryKind.FEEDBACK.value,
                "description": "El usuario corrige o evalúa lo que hizo el asistente",
            },
            {"value": NO_MEMORY_KIND, "description": "Nada duradero"},
        ],
    },
    {
        "type": "predicate",
        "name": CONTAINS_SECRET,
        "instructions": "El registro contiene un número de tarjeta, una contraseña, un PIN, un "
        "código de un solo uso, una respuesta de seguridad o cualquier otra credencial.",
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
                "instructions": "El registro respalda directamente esta afirmación sobre el "
                "usuario, y describe algo duradero y no una solicitud puntual. "
                f"Afirmación: «{draft}»",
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
