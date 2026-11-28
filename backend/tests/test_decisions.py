import json
from functools import partial

import httpx
import pytest
from openai import AsyncOpenAI

from contracts.decisions import (
    ChoiceOption,
    ChoiceQuestion,
    DecisionInput,
    PredicateQuestion,
    ScoreLevel,
    ScoreQuestion,
)
from modules.decisions import DecisionsService, DecisionsUnavailableError

USAGE = {
    "input_tokens": 1,
    "input_tokens_details": {"cache_write_tokens": 0, "cached_tokens": 0},
    "output_tokens": 1,
    "output_tokens_details": {"reasoning_tokens": 0},
    "total_tokens": 2,
}
QUESTIONS = [
    PredicateQuestion(name="is_subscription", instructions="The charge is a subscription."),
    ChoiceQuestion(
        name="category",
        instructions="The spend category.",
        choices=[ChoiceOption(value="food"), ChoiceOption(value="subscriptions")],
    ),
    ScoreQuestion(
        name="salience",
        instructions="How notable is it?",
        levels=[ScoreLevel(label="low"), ScoreLevel(label="high")],
    ),
]


def _respond(
    answers: list[dict] | None, sent: list[dict], request: httpx.Request
) -> httpx.Response:
    sent.append(json.loads(request.content))
    if answers is None:
        return httpx.Response(500, json={"error": {"message": "down"}})
    return httpx.Response(200, json={"answers": answers, "model": "gpt-6-luna", "usage": USAGE})


def _service(answers: list[dict] | None, sent: list[dict]) -> DecisionsService:
    transport = httpx.MockTransport(partial(_respond, answers, sent))
    client = AsyncOpenAI(
        api_key="test", max_retries=0, http_client=httpx.AsyncClient(transport=transport)
    )
    return DecisionsService(client, "gpt-6-luna")


async def test_answers_map_by_name_and_refusal_is_none() -> None:
    sent: list[dict] = []
    service = _service(
        [
            {"type": "predicate", "name": "is_subscription", "probability": 0.92},
            {
                "type": "choice",
                "name": "category",
                "choice": "subscriptions",
                "confidence": 0.8,
                "probabilities": [],
            },
            {"type": "refusal", "name": "salience"},
        ],
        sent,
    )
    answers = await service.ask(
        DecisionInput(text="NETFLIX.COM", data={"amount": 9.99}, context="A card charge."),
        QUESTIONS,
    )
    assert answers.probability("is_subscription", default=0.0) == 0.92
    assert answers.choice("category", min_confidence=0.7) == "subscriptions"
    assert answers.choice("category", min_confidence=0.9) is None
    assert answers.answers["salience"] is None
    assert answers.score("salience", default=0.0) == 0.0
    roles = [message["role"] for message in sent[0]["input"]]
    assert roles == ["developer", "user", "user"]
    assert [question["type"] for question in sent[0]["questions"]] == [
        "predicate",
        "choice",
        "score",
    ]


async def test_api_error_raises_unavailable() -> None:
    with pytest.raises(DecisionsUnavailableError):
        await _service(None, []).ask(DecisionInput(text="x"), QUESTIONS)


async def test_missing_key_raises_unavailable() -> None:
    with pytest.raises(DecisionsUnavailableError):
        await DecisionsService(None, "gpt-6-luna").ask(DecisionInput(text="x"), QUESTIONS)
