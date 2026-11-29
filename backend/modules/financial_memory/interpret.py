"""L3: Claude writes the fact statements and the event titles. Nothing else.

The model gets signals, never raw rows. Code drops any id that was not in the input,
removes any number that no measurement supports and falls back to a fixed text.
"""

import asyncio
import json
import re
from collections.abc import Iterable

from clients.llm import LlmGatewayClient
from clients.prompts import PromptsClient
from contracts.financial_memory import EventTitleDrafts, FactStatementDrafts
from contracts.prompts import PromptId
from contracts.statements import LlmExtraction
from core.logging_config import get_logger
from modules.financial_memory.types import Signal

logger = get_logger(__name__)

BATCH_SIZE = 25
STATEMENT_PREFIX = "El usuario"
MAX_STATEMENT_CHARS = 200
MAX_TITLE_CHARS = 60
MAX_NARRATIVE_CHARS = 200
NUMERIC_TOLERANCE = 0.05
"""Looser than the evidence binding: prose may round ("about 8,000")."""
NUMERAL = re.compile(r"\$?\d[\d.,]*")
THOUSANDS = re.compile(r"^\d{1,3}([.,]\d{3})+$")
PROMPT_OMITTED_KEYS = frozenset({"transaction_ids", "bank_slug", "card_last4"})


class Interpreter:
    def __init__(self, llm: LlmGatewayClient, prompts: PromptsClient) -> None:
        self._llm = llm
        self._prompts = prompts

    async def statements(self, signals: list[Signal]) -> dict[str, str]:
        """signal_id to statement. A missing id means the caller uses its fallback."""
        drafts = await self._batched(PromptId.FINANCIAL_SEMANTIC, signals, FactStatementDrafts)
        known = {signal.signal_id: signal for signal in signals}
        accepted: dict[str, str] = {}
        for batch in drafts:
            for draft in batch.statements:
                signal = known.get(draft.signal_id)
                if signal is None:
                    continue
                statement = scrub_numerals(draft.statement, measured_numbers(signal))
                if statement.startswith(STATEMENT_PREFIX):
                    accepted[draft.signal_id] = statement[:MAX_STATEMENT_CHARS]
        return accepted

    async def titles(self, signals: list[Signal]) -> dict[str, tuple[str, str]]:
        """signal_id to (title, narrative)."""
        drafts = await self._batched(PromptId.FINANCIAL_EPISODIC, signals, EventTitleDrafts)
        known = {signal.signal_id: signal for signal in signals}
        accepted: dict[str, tuple[str, str]] = {}
        for batch in drafts:
            for draft in batch.events:
                signal = known.get(draft.signal_id)
                if signal is None:
                    continue
                numbers = measured_numbers(signal)
                title = scrub_numerals(draft.title, numbers)[:MAX_TITLE_CHARS]
                if title:
                    narrative = scrub_numerals(draft.narrative, numbers)[:MAX_NARRATIVE_CHARS]
                    accepted[draft.signal_id] = (title, narrative)
        return accepted

    async def _batched[SchemaT: LlmExtraction](
        self, prompt_id: PromptId, signals: list[Signal], schema: type[SchemaT]
    ) -> list[SchemaT]:
        if not signals:
            return []
        system = self._prompts.get_text_prompt(prompt_id)
        batches = [
            signals[start : start + BATCH_SIZE] for start in range(0, len(signals), BATCH_SIZE)
        ]
        results = await asyncio.gather(
            *(self._one(system, batch, schema) for batch in batches), return_exceptions=True
        )
        accepted = []
        for result in results:
            if isinstance(result, BaseException):
                logger.warning("financial_prose_failed", prompt=prompt_id.value, error=str(result))
            else:
                accepted.append(result)
        return accepted

    async def _one[SchemaT: LlmExtraction](
        self, system: str, batch: list[Signal], schema: type[SchemaT]
    ) -> SchemaT:
        payload = json.dumps(
            [_compact(signal) for signal in batch], ensure_ascii=False, default=str
        )
        return await self._llm.extract("main", system, f"<signals>{payload}</signals>", schema)


def _compact(signal: Signal) -> dict[str, object]:
    return {
        "signal_id": signal.signal_id,
        "type": signal.type,
        "subject": signal.subject_display,
        "dimension": signal.dimension,
        "measurement": {
            key: value
            for key, value in signal.measurement.items()
            if key not in PROMPT_OMITTED_KEYS
        },
    }


def measured_numbers(signal: Signal) -> list[float]:
    return list(_numbers(signal.measurement.values()))


def _numbers(values: Iterable[object]) -> Iterable[float]:
    for value in values:
        if isinstance(value, bool):
            continue
        if isinstance(value, int | float):
            yield float(value)
        elif isinstance(value, list):
            yield from _numbers(value)


def _parse_numeral(raw: str) -> float | None:
    text = raw.lstrip("$").rstrip(".,")
    if THOUSANDS.match(text):
        text = re.sub(r"[.,]", "", text)
    else:
        text = text.replace(",", "")
    try:
        return float(text)
    except ValueError:
        return None


def _supported(raw: str, allowed: list[float]) -> bool:
    value = _parse_numeral(raw)
    if value is None:
        return True
    return any(abs(value - number) / number <= NUMERIC_TOLERANCE for number in allowed if number)


def scrub_numerals(prose: str, allowed: list[float]) -> str:
    """Remove each numeral that is not within 5% of a measured value."""
    scrubbed = NUMERAL.sub(
        lambda match: match.group(0) if _supported(match.group(0), allowed) else "", prose
    )
    return re.sub(r"\s{2,}", " ", scrubbed).strip()
