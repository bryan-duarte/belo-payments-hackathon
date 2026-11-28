import hashlib
import re
from collections.abc import Sequence
from datetime import date
from statistics import median

from contracts.financial_memory import Certainty
from modules.financial_memory.types import Signal, Txn

CONFIDENCE_CAP = 0.97
"""Nothing this pipeline measures is certain, so no signal claims 1.0."""

CURRENCY_SCALE = {"USD": 1, "USDC": 1, "CLP": 900, "ARS": 1000, "BRL": 5, "MXN": 18, "COP": 4000}
"""Local units per USD. Every Vera threshold is in USD, so a CLP purchase needs the scale."""
ROUND_MULTIPLE = {"CLP": 1000, "ARS": 1000, "COP": 1000}
DEFAULT_ROUND_MULTIPLE = 10

NON_WORD = re.compile(r"[^a-z0-9]+")


def money_floor(usd: float, currency: str) -> float:
    return usd * CURRENCY_SCALE.get(currency, 1)


def is_round_amount(amount: float, currency: str) -> bool:
    """A round amount above the floor is a number that a person chose, not a price."""
    multiple = ROUND_MULTIPLE.get(currency, DEFAULT_ROUND_MULTIPLE)
    return amount >= money_floor(20, currency) and amount % multiple == 0


def day_gaps(days: Sequence[date]) -> list[int]:
    ordered = sorted(days)
    return [(later - earlier).days for earlier, later in zip(ordered, ordered[1:], strict=False)]


def mad(values: Sequence[float], center: float) -> float:
    """Median absolute deviation about `center`."""
    return float(median(abs(value - center) for value in values)) if values else 0.0


def signal_id(signal_type: str, subject_key: str, *extra: str) -> str:
    digest = hashlib.sha256("|".join([signal_type, subject_key, *extra]).encode()).hexdigest()
    return f"sig_{signal_type}_{subject_key}_{digest[:8]}"


def predicate_key(*parts: object) -> str:
    joined = "_".join(str(part) for part in parts if part not in (None, ""))
    return re.sub(r"_{2,}", "_", NON_WORD.sub("_", joined.lower()).strip("_"))


def make_signal(
    signal_type: str,
    subject_key: str,
    subject_display: str,
    measurement: dict[str, object],
    evidence: Sequence[Txn],
    confidence: float,
    dimension: str | None = None,
    extra_hash: Sequence[str] = (),
) -> Signal:
    return Signal(
        signal_id=signal_id(signal_type, subject_key, *extra_hash),
        type=signal_type,
        subject_key=subject_key,
        subject_display=subject_display or subject_key,
        dimension=dimension,
        measurement=measurement,
        evidence=tuple(sorted(evidence, key=lambda txn: (txn.posted_at, txn.id))),
        confidence=round(max(0.0, min(CONFIDENCE_CAP, confidence)), 4),
    )


def window_span_days(txns: Sequence[Txn]) -> int:
    if len(txns) < 2:
        return 0
    return (max(txn.posted_at for txn in txns) - min(txn.posted_at for txn in txns)).days


def life_signal(
    signal_type: str,
    subject_key: str,
    subject_display: str,
    measurement: dict[str, object],
    evidence: Sequence[Txn],
    confidence: float,
    certainty: Certainty,
    life_domain: str,
    occurred_at: date,
    extra_hash: Sequence[str] = (),
) -> Signal:
    """An episodic signal. `certainty` tells the prose to assert or to hedge."""
    body = {
        "certainty": certainty.value,
        "life_domain": life_domain,
        **measurement,
        "occurred_at": occurred_at.isoformat(),
    }
    return make_signal(
        signal_type,
        subject_key,
        subject_display,
        body,
        evidence,
        confidence,
        extra_hash=(certainty.value, *extra_hash),
    )
