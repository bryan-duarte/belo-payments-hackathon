"""L2.5: what a merchant is, judged by the Decisions API. Code never pattern-matches a name."""

import asyncio

from clients.decisions import DecisionsClient
from contracts.decisions import (
    ChoiceOption,
    ChoiceQuestion,
    DecisionAnswers,
    DecisionInput,
    DecisionQuestion,
    PredicateQuestion,
)
from contracts.financial_memory import (
    LIFE_DOMAINS,
    OTHER_CATEGORY,
    SPEND_CATEGORIES,
    CommitmentKind,
    MerchantEvidence,
    MerchantProfile,
)
from core.logging_config import get_logger

logger = get_logger(__name__)

CHOICE_MIN_CONFIDENCE = 0.5
PREDICATE_THRESHOLD = 0.5
DOMAIN_THRESHOLD = 0.6
PARALLEL_REQUESTS = 8

CONTEXT = (
    "You classify one merchant descriptor from a Chilean bank or credit card statement. "
    "The data holds the descriptor variants, how often it appears and the median amount. "
    "Judge what the merchant is, not the user."
)
QUESTIONS: list[DecisionQuestion] = [
    ChoiceQuestion(
        name="commitment_kind",
        instructions="How does this merchant charge the user? Judge the merchant, not the amount.",
        choices=[
            ChoiceOption(value="bill", description="Utility, rent, telecom, insurance, tuition"),
            ChoiceOption(value="subscription", description="Cancelable plan: streaming, gym, apps"),
            ChoiceOption(value="habit", description="Repeat purchases with no contract"),
            ChoiceOption(value="credit", description="Loans, installments, BNPL"),
        ],
    ),
    ChoiceQuestion(
        name="spend_category",
        instructions="Main category of what the user buys here.",
        choices=[ChoiceOption(value=category) for category in SPEND_CATEGORIES],
    ),
    PredicateQuestion(
        name="is_merchant_spend",
        instructions=(
            "Is this a purchase from a business, not a transfer, ATM, fee or card payment?"
        ),
    ),
    PredicateQuestion(name="is_person", instructions="Is the counterparty a private person?"),
    PredicateQuestion(
        name="is_own_transfer",
        instructions=(
            "Is this a payment to the user's own card or account, or a move between the "
            "user's own accounts, rather than spending or income?"
        ),
    ),
    PredicateQuestion(
        name="is_online",
        instructions="Does the user buy from this merchant online, by web or app?",
    ),
    PredicateQuestion(
        name="discount_worthy",
        instructions=(
            "Do consumer discounts, promos or cheaper plans plausibly exist for this "
            "merchant in Chile?"
        ),
    ),
    *[
        PredicateQuestion(
            name=f"domain_{domain}",
            instructions=f"Does this merchant belong to the '{domain}' life domain?",
        )
        for domain in LIFE_DOMAINS
    ],
]


class MerchantClassifier:
    def __init__(self, decisions: DecisionsClient) -> None:
        self._decisions = decisions
        self._slots = asyncio.Semaphore(PARALLEL_REQUESTS)

    async def classify(self, evidence: MerchantEvidence) -> MerchantProfile | None:
        """None when the Decisions call fails. The caller uses the silent default, uncached."""
        async with self._slots:
            try:
                answers = await self._decisions.ask(
                    DecisionInput(data=evidence.model_dump(mode="json"), context=CONTEXT),
                    QUESTIONS,
                )
            except Exception:
                logger.warning("merchant_classification_failed", merchant=evidence.merchant_key)
                return None
        return _profile(evidence, answers)

    async def classify_many(self, items: list[MerchantEvidence]) -> list[MerchantProfile | None]:
        return list(await asyncio.gather(*(self.classify(item) for item in items)))


def _profile(evidence: MerchantEvidence, answers: DecisionAnswers) -> MerchantProfile:
    commitment = answers.choice("commitment_kind", CHOICE_MIN_CONFIDENCE)
    category = answers.choice("spend_category", CHOICE_MIN_CONFIDENCE)
    return MerchantProfile(
        merchant_key=evidence.merchant_key,
        commitment_kind=CommitmentKind(commitment) if commitment else CommitmentKind.HABIT,
        spend_category=category if category in SPEND_CATEGORIES else OTHER_CATEGORY,
        is_merchant_spend=_yes(answers, "is_merchant_spend", default=1.0),
        is_person=_yes(answers, "is_person"),
        is_own_transfer=_yes(answers, "is_own_transfer"),
        is_online=_yes(answers, "is_online"),
        discount_worthy=answers.probability("discount_worthy", default=0.0),
        life_domains=tuple(
            domain
            for domain in LIFE_DOMAINS
            if answers.probability(f"domain_{domain}", default=0.0) >= DOMAIN_THRESHOLD
        ),
        brand_display=evidence.brand_display,
    )


def _yes(answers: DecisionAnswers, name: str, default: float = 0.0) -> bool:
    return answers.probability(name, default=default) >= PREDICATE_THRESHOLD
