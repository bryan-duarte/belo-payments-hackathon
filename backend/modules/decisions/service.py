import json

from openai import AsyncOpenAI, OpenAIError
from openai.types.decision import Answer
from openai.types.decision_create_params import InputUnionMember1, Question

from contracts.decisions import (
    ChoiceAnswer,
    ChoiceQuestion,
    DecisionAnswers,
    DecisionInput,
    DecisionQuestion,
    PredicateAnswer,
    PredicateQuestion,
    ScoreAnswer,
)
from core.logging_config import get_logger
from modules.decisions.errors import DecisionsUnavailableError

logger = get_logger(__name__)


class DecisionsService:
    """Classifications only. With no client (no API key) every call is unavailable."""

    def __init__(self, client: AsyncOpenAI | None, model: str) -> None:
        self._client = client
        self._model = model

    async def ask(
        self, decision_input: DecisionInput, questions: list[DecisionQuestion]
    ) -> DecisionAnswers:
        if self._client is None:
            raise DecisionsUnavailableError("no decisions api key")
        try:
            response = await self._client.decisions.create(
                model=self._model,
                input=_to_openai_input(decision_input),
                questions=[_to_openai_question(question) for question in questions],
            )
        except OpenAIError as error:
            logger.exception("decisions_unavailable", questions=len(questions))
            raise DecisionsUnavailableError from error
        return DecisionAnswers(
            answers={answer.name: _to_answer(answer) for answer in response.answers if answer.name}
        )


def _to_openai_input(decision_input: DecisionInput) -> list[InputUnionMember1]:
    messages: list[InputUnionMember1] = []
    if decision_input.context:
        messages.append({"type": "message", "role": "developer", "content": decision_input.context})
    if decision_input.text:
        messages.append({"type": "message", "role": "user", "content": decision_input.text})
    if decision_input.data is not None:
        content = json.dumps(decision_input.data, ensure_ascii=False, default=str)
        messages.append({"type": "message", "role": "user", "content": content})
    return messages


def _to_openai_question(question: DecisionQuestion) -> Question:
    if isinstance(question, PredicateQuestion):
        return {"type": "predicate", "name": question.name, "instructions": question.instructions}
    if isinstance(question, ChoiceQuestion):
        return {
            "type": "choice",
            "name": question.name,
            "instructions": question.instructions,
            "choices": [option.model_dump(exclude_none=True) for option in question.choices],
        }
    return {
        "type": "score",
        "name": question.name,
        "instructions": question.instructions,
        "levels": [level.model_dump(exclude_none=True) for level in question.levels],
    }


def _to_answer(answer: Answer) -> PredicateAnswer | ChoiceAnswer | ScoreAnswer | None:
    match answer.type:
        case "predicate":
            return PredicateAnswer(probability=answer.probability)
        case "choice" if isinstance(answer.choice, str):
            return ChoiceAnswer(choice=answer.choice, confidence=answer.confidence)
        case "score":
            return ScoreAnswer(score=answer.score, confidence=answer.confidence)
        case _:
            return None
