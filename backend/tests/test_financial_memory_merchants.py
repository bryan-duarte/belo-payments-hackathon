from datetime import date

import pytest

from contracts.financial_memory import CommitmentKind, MerchantEvidence
from modules.financial_memory.merchant_classifier import MerchantClassifier
from modules.financial_memory.normalize import (
    UNRESOLVED,
    build_txns,
    display_name,
    merchant_key,
    pair_refunds,
)
from tests.financial_fixtures import NETFLIX, FakeDecisions, row


@pytest.mark.parametrize(
    ("descriptor", "key"),
    [
        ("MCDONALDS LAS CONDES 0234", "mcdonalds"),
        ("MCDONALD'S PROVIDENCIA", "mcdonalds"),
        ("COMPRA MERCADOPAGO*UBER TRIP", "uber_trip"),
        ("PAGO ENEL DISTRIBUCION", "enel_distribucion"),
        ("NETFLIX.COM", "netflix_com"),
        ("4457", UNRESOLVED),
    ],
)
def test_merchant_key(descriptor: str, key: str) -> None:
    assert merchant_key(descriptor) == key


def test_display_name_drops_the_store_code_and_the_comuna() -> None:
    assert display_name("MCDONALD'S PROVIDENCIA 0012") == "Mcdonald's"


@pytest.mark.parametrize(
    ("descriptor", "display"),
    [
        ("FALABELLA.COM CUOTA 2/6", "Falabella.com"),
        ("PARIS 03/12", "Paris"),
        ("LIDER EXPRESS", "Lider Express"),
    ],
)
def test_display_name_drops_the_installment(descriptor: str, display: str) -> None:
    assert display_name(descriptor) == display


def test_installments_of_one_purchase_share_the_merchant_key() -> None:
    assert merchant_key("FALABELLA.COM CUOTA 2/6") == merchant_key("FALABELLA.COM")


def test_refund_cancels_both_legs() -> None:
    rows = [
        row("FALABELLA", 49990, date(2026, 10, 1)),
        row("FALABELLA", 49990, date(2026, 10, 9), direction="credit"),
        row("FALABELLA", 15000, date(2026, 10, 2)),
    ]
    txns = build_txns(rows, {})
    assert pair_refunds(txns) == {txns[0].id, txns[2].id}


def _evidence(key: str) -> MerchantEvidence:
    return MerchantEvidence(
        merchant_key=key,
        brand_display="Netflix.com",
        descriptors=["NETFLIX.COM"],
        occurrences=3,
        amount_median=7990.0,
        currency="CLP",
        directions=["debit"],
    )


async def test_classifier_reads_the_decisions_answers() -> None:
    profile = await MerchantClassifier(FakeDecisions({"netflix_com": NETFLIX})).classify(
        _evidence("netflix_com")
    )
    assert profile is not None
    assert profile.commitment_kind is CommitmentKind.SUBSCRIPTION
    assert profile.spend_category == "streaming"
    assert profile.is_merchant_spend


async def test_classifier_failure_gives_none() -> None:
    assert await MerchantClassifier(FakeDecisions(fail=True)).classify(_evidence("x_y")) is None
