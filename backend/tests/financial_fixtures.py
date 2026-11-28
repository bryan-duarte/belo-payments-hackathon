from datetime import date
from decimal import Decimal
from uuid import uuid4

from contracts.belo import TransactionDirection
from contracts.decisions import (
    ChoiceAnswer,
    DecisionAnswers,
    DecisionInput,
    DecisionQuestion,
    PredicateAnswer,
    ScoreAnswer,
)
from contracts.money import Currency, Money
from contracts.statements import StatementTransaction


def row(
    description: str,
    amount: float,
    posted_at: date,
    direction: str = "debit",
    currency: str = "CLP",
    bank_slug: str = "bci",
    card_last4: str | None = "1234",
) -> StatementTransaction:
    return StatementTransaction(
        id=uuid4(),
        statement_id=uuid4(),
        bank_slug=bank_slug,
        card_last4=card_last4,
        posted_at=posted_at,
        description=description,
        amount=Money(amount=Decimal(str(amount)), currency=Currency(currency)),
        direction=TransactionDirection(direction),
        installment=None,
    )


class FakeDecisions:
    """Answers per merchant key. Unknown keys get no answers, so every default applies."""

    def __init__(
        self,
        merchants: dict[str, dict[str, object]] | None = None,
        score: float | None = 5.0,
        fail: bool = False,
    ) -> None:
        self._merchants = merchants or {}
        self._score = score
        self._fail = fail
        self.calls: list[DecisionInput] = []

    async def ask(
        self, decision_input: DecisionInput, questions: list[DecisionQuestion]
    ) -> DecisionAnswers:
        self.calls.append(decision_input)
        if self._fail:
            raise RuntimeError("decisions down")
        if questions[0].name == "salience":
            if self._score is None:
                raise RuntimeError("no score")
            return DecisionAnswers(
                answers={"salience": ScoreAnswer(score=self._score, confidence=0.9)}
            )
        key = (decision_input.data or {}).get("merchant_key")
        return DecisionAnswers(answers=_answers(self._merchants.get(str(key), {})))


def _answers(spec: dict[str, object]) -> dict[str, PredicateAnswer | ChoiceAnswer | None]:
    answers: dict[str, PredicateAnswer | ChoiceAnswer | None] = {}
    for name, value in spec.items():
        if name == "domains":
            for domain in value:  # type: ignore[union-attr]
                answers[f"domain_{domain}"] = PredicateAnswer(probability=0.9)
        elif isinstance(value, str):
            answers[name] = ChoiceAnswer(choice=value, confidence=0.9)
        else:
            answers[name] = PredicateAnswer(probability=float(value))  # type: ignore[arg-type]
    return answers


NETFLIX = {"commitment_kind": "subscription", "spend_category": "streaming", "discount_worthy": 0.8}
MCDONALDS = {"commitment_kind": "habit", "spend_category": "fast_food", "discount_worthy": 0.9}
EMPLOYER = {"is_merchant_spend": 0.0, "spend_category": "financial"}
