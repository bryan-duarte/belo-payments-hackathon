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
    "Clasificas un descriptor de comercio de una cartola bancaria o de tarjeta de crédito "
    "chilena. Los datos traen las variantes del descriptor, cuántas veces aparece y el monto "
    "mediano. Juzga qué es el comercio, no al usuario."
)
QUESTIONS: list[DecisionQuestion] = [
    ChoiceQuestion(
        name="commitment_kind",
        instructions="¿Cómo le cobra este comercio al usuario? Juzga el comercio, no el monto.",
        choices=[
            ChoiceOption(
                value="bill",
                description="Cuentas básicas, arriendo, telefonía, seguros, colegiatura",
            ),
            ChoiceOption(
                value="subscription",
                description="Plan que se puede cancelar: streaming, gimnasio, apps",
            ),
            ChoiceOption(value="habit", description="Compras repetidas sin contrato"),
            ChoiceOption(
                value="credit", description="Préstamos, cuotas, compra ahora y paga después"
            ),
        ],
    ),
    ChoiceQuestion(
        name="spend_category",
        instructions="Categoría principal de lo que el usuario compra aquí.",
        choices=[ChoiceOption(value=category) for category in SPEND_CATEGORIES],
    ),
    PredicateQuestion(
        name="is_merchant_spend",
        instructions=(
            "¿Es una compra a un negocio, y no una transferencia, giro en cajero, comisión o "
            "pago de tarjeta?"
        ),
    ),
    PredicateQuestion(name="is_person", instructions="¿La contraparte es una persona natural?"),
    PredicateQuestion(
        name="is_own_transfer",
        instructions=(
            "¿Es un pago a la propia tarjeta o cuenta del usuario, o un movimiento entre "
            "cuentas del mismo usuario, y no un gasto o un ingreso?"
        ),
    ),
    PredicateQuestion(
        name="is_online",
        instructions="¿El usuario le compra a este comercio en línea, por web o app?",
    ),
    PredicateQuestion(
        name="discount_worthy",
        instructions=(
            "¿Es plausible que existan descuentos, promociones o planes más baratos para "
            "consumidores en este comercio en Chile?"
        ),
    ),
    *[
        PredicateQuestion(
            name=f"domain_{domain}",
            instructions=f"¿Este comercio pertenece al ámbito de vida '{domain}'?",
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
