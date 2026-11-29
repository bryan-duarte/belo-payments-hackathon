"""How much an episodic signal matters, as a Decisions score from 1 to 10."""

import asyncio

from clients.decisions import DecisionsClient
from contracts.decisions import DecisionInput, ScoreLevel, ScoreQuestion
from core.logging_config import get_logger
from modules.financial_memory.types import Signal

logger = get_logger(__name__)

DEFAULT_IMPORTANCE = 0.5
MIN_SCORE = 1
MAX_SCORE = 10
PARALLEL_REQUESTS = 8
SALIENCE_QUESTION = ScoreQuestion(
    name="salience",
    instructions=(
        "¿Cuánto le importa este evento financiero al usuario? Un cambio de vida (una mudanza, "
        "un episodio de salud, un préstamo nuevo, la pérdida de un ingreso) importa más que una "
        "compra de rutina."
    ),
    levels=[ScoreLevel(label=str(level)) for level in range(MIN_SCORE, MAX_SCORE + 1)],
)


class SalienceScorer:
    def __init__(self, decisions: DecisionsClient) -> None:
        self._decisions = decisions
        self._slots = asyncio.Semaphore(PARALLEL_REQUESTS)

    async def importance(self, signal: Signal) -> float:
        """`score / 10`. Any failure gives 0.5."""
        async with self._slots:
            try:
                answers = await self._decisions.ask(
                    DecisionInput(
                        data={
                            "type": signal.type,
                            "subject": signal.subject_display,
                            "measurement": signal.measurement,
                        }
                    ),
                    [SALIENCE_QUESTION],
                )
            except Exception:
                logger.warning("salience_failed", signal_type=signal.type)
                return DEFAULT_IMPORTANCE
        score = answers.score("salience", default=DEFAULT_IMPORTANCE * MAX_SCORE)
        return round(min(MAX_SCORE, max(0.0, score)) / MAX_SCORE, 4)

    async def importance_by_signal(self, signals: list[Signal]) -> dict[str, float]:
        scores = await asyncio.gather(*(self.importance(signal) for signal in signals))
        return {signal.signal_id: score for signal, score in zip(signals, scores, strict=True)}
