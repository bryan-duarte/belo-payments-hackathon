"""L1: statement rows to normalized transactions.

The merchant key is purely syntactic, so every fact id built from it is reproducible from
the descriptor alone. What a merchant means comes from the classifier, never from here.
"""

import re
import string
import unicodedata
from collections import Counter, defaultdict
from statistics import median

from contracts.financial_memory import MerchantEvidence, MerchantProfile
from contracts.statements import StatementTransaction
from modules.financial_memory.types import Txn

UNRESOLVED = "unresolved"
KEY_TOKENS = 3
MAX_DESCRIPTORS = 3
REFUND_WINDOW_DAYS = 14
REFUND_AMOUNT_TOLERANCE = 0.01

PROCESSOR_PREFIXES = (
    "sq *",
    "sq*",
    "tst*",
    "tst *",
    "pp*",
    "pp *",
    "paypal *",
    "paypal*",
    "dd *",
    "dd*",
    "pos ",
    "pos*",
    "ach ",
    "ach*",
    "ckcd ",
    "cd ",
    "ud ",
    "compra ",
    "pago ",
    "mercadopago*",
    "mercadopago *",
    "merpago*",
)
LOCATION_SUFFIXES = (
    "las condes",
    "providencia",
    "santiago",
    "stgo",
    "nunoa",
    "vitacura",
    "lo barnechea",
    "la reina",
    "penalolen",
    "macul",
    "la florida",
    "puente alto",
    "maipu",
    "estacion central",
    "san miguel",
    "recoleta",
    "independencia",
    "huechuraba",
    "quilicura",
    "conchali",
    "renca",
    "cerrillos",
    "la cisterna",
    "san bernardo",
    "colina",
    "vina del mar",
    "valparaiso",
    "concepcion",
    "temuco",
    "antofagasta",
    "la serena",
    "rancagua",
    "talca",
    "chillan",
    "iquique",
    "puerto montt",
    "chile",
    "cl",
)
MIN_BRAND_PREFIX_CHARS = 3
CORPORATE_SUFFIXES = frozenset({"inc", "ltd", "llc", "spa", "sa", "ltda", "tc", "corp"})
FOREIGN_COUNTRY_CODES = frozenset(
    {"co", "nl", "us", "gb", "ie", "sg", "br", "ar", "pe", "mx", "es", "de", "fr", "ca", "uy"}
)
INSTALLMENT_RATE = re.compile(r"\s+tasa int.*$")
TRAILING_INSTALLMENT = re.compile(r"\s+(?:cuota\s*)?\d{1,2}\s*/\s*\d{1,2}\s*$")
TRAILING_STORE = re.compile(r"\s+\d{2,6}\s*$")
TRAILING_REFERENCE = re.compile(
    r"\s+(?:[#*][a-z0-9]{2,}|(?=[a-z0-9]{6,}$)[a-z0-9]*\d[a-z0-9]*|\d{6,})\s*$"
)
APOSTROPHES = re.compile(r"['’`]")
NON_ALNUM = re.compile(r"[^a-z0-9 ]+")
NON_DISPLAY = re.compile(r"[^a-z0-9'. ]+")


def _ascii_lower(raw: str) -> str:
    folded = unicodedata.normalize("NFKD", raw.strip().lower())
    return "".join(char for char in folded if not unicodedata.combining(char))


def _strip_prefixes(text: str) -> str:
    stripped = True
    while stripped:
        stripped = False
        for prefix in PROCESSOR_PREFIXES:
            if text.startswith(prefix):
                text = text[len(prefix) :].strip()
                stripped = True
    return text


def _strip_codes(text: str) -> str:
    previous = None
    while previous != text:
        previous = text
        text = TRAILING_INSTALLMENT.sub("", text)
        text = TRAILING_REFERENCE.sub("", TRAILING_STORE.sub("", text))
    return text


def _strip_locations(tokens: list[str]) -> list[str]:
    joined = " ".join(tokens)
    stripped = True
    while stripped:
        stripped = False
        for location in LOCATION_SUFFIXES:
            if joined.endswith(f" {location}"):
                joined = joined[: -len(location) - 1].strip()
                stripped = True
    return joined.split()


def _clean_tokens(raw: str, keep: re.Pattern[str]) -> list[str]:
    text = _strip_codes(_strip_prefixes(APOSTROPHES.sub("'", _ascii_lower(raw))))
    return _strip_locations(keep.sub(" ", text).split())


def _is_unresolvable(key: str) -> bool:
    compact = key.replace("_", "")
    return len(compact) < 3 or compact.isdigit()


def merchant_key(raw: str) -> str:
    """lowercase, strip processor prefixes, store codes and the comuna, first 3 tokens."""
    tokens = _clean_tokens(APOSTROPHES.sub("", raw), NON_ALNUM)
    key = "_".join(tokens[:KEY_TOKENS])
    return UNRESOLVED if _is_unresolvable(key) else key


def display_name(raw: str) -> str:
    """The brand a person would say: "UBER *TRIP HELP.UBER.COM" is "Uber"."""
    tokens = _display_tokens(_brand_part(raw))
    return string.capwords(" ".join(tokens)) or raw.strip()


def _brand_part(raw: str) -> str:
    """A processor prefix ("MP *SONY") names the processor; a brand prefix ("UBER *TRIP")
    names the brand."""
    brand, star, product = _strip_prefixes(_ascii_lower(raw)).partition("*")
    if not star:
        return brand
    return brand if len(brand.strip()) >= MIN_BRAND_PREFIX_CHARS else product


def _display_tokens(text: str) -> list[str]:
    raw_tokens = _clean_tokens(INSTALLMENT_RATE.sub("", text), NON_DISPLAY)
    tokens = [
        _domain_label(token) if position == 0 else token.strip(".")
        for position, token in enumerate(raw_tokens)
        if position == 0 or "." not in token.strip(".")
    ]
    words = [
        token
        for token in tokens
        if token and token not in CORPORATE_SUFFIXES and not any(c.isdigit() for c in token)
    ]
    while words and words[-1] in FOREIGN_COUNTRY_CODES:
        words.pop()
    return list(dict.fromkeys(words))


def _domain_label(token: str) -> str:
    """ "netflix.com" is the brand Netflix."""
    return token.strip(".").split(".")[0]


def brand_displays(rows: list[StatementTransaction]) -> dict[str, str]:
    """Deterministic: the most frequent descriptor of each key, cleaned and in title case."""
    descriptors: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        descriptors[merchant_key(row.description)][row.description] += 1
    return {key: display_name(counter.most_common(1)[0][0]) for key, counter in descriptors.items()}


def merchant_evidence(rows: list[StatementTransaction]) -> list[MerchantEvidence]:
    grouped: dict[str, list[StatementTransaction]] = defaultdict(list)
    for row in rows:
        key = merchant_key(row.description)
        if key != UNRESOLVED:
            grouped[key].append(row)
    displays = brand_displays(rows)
    return [
        MerchantEvidence(
            merchant_key=key,
            brand_display=displays[key],
            descriptors=[
                text
                for text, _ in Counter(r.description for r in group).most_common(MAX_DESCRIPTORS)
            ],
            occurrences=len(group),
            amount_median=float(median(row.amount.amount for row in group)),
            currency=group[-1].amount.currency.value,
            directions=sorted({row.direction.value for row in group}),
        )
        for key, group in sorted(grouped.items())
    ]


def build_txns(rows: list[StatementTransaction], profiles: dict[str, MerchantProfile]) -> list[Txn]:
    displays = brand_displays(rows)
    txns = []
    for row in rows:
        if row.amount.amount == 0:
            continue
        key = merchant_key(row.description)
        profile = profiles.get(key)
        txns.append(
            Txn(
                id=str(row.id),
                posted_at=row.posted_at,
                amount=float(abs(row.amount.amount)),
                direction=row.direction.value,
                currency=row.amount.currency.value,
                merchant_key=key,
                brand_display=displays.get(key) or display_name(row.description),
                description=row.description,
                bank_slug=row.bank_slug,
                card_last4=row.card_last4,
                category=profile.spend_category if profile else "",
                is_own_transfer=bool(profile and profile.is_own_transfer),
            )
        )
    return sorted(txns, key=lambda txn: (txn.posted_at, txn.id))


def pair_refunds(txns: list[Txn]) -> set[str]:
    """Ids of both legs of each refund: same merchant, amount within 1%, 14 days apart."""
    cancelled: set[str] = {txn.id for txn in txns if txn.is_own_transfer}
    debits = [txn for txn in txns if txn.is_debit and txn.id not in cancelled]
    credits = [txn for txn in txns if not txn.is_debit and txn.id not in cancelled]
    for credit in credits:
        for debit in debits:
            if debit.id in cancelled or debit.merchant_key == UNRESOLVED:
                continue
            if (debit.merchant_key, debit.currency) != (credit.merchant_key, credit.currency):
                continue
            if abs((credit.posted_at - debit.posted_at).days) > REFUND_WINDOW_DAYS:
                continue
            if abs(credit.amount - debit.amount) / debit.amount <= REFUND_AMOUNT_TOLERANCE:
                cancelled.update({debit.id, credit.id})
                break
    return cancelled
