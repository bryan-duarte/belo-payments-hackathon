import re
import unicodedata
from dataclasses import dataclass

GENERIC_SUBJECT_WORDS = ("estado de cuenta", "cartola", "statement")


@dataclass(frozen=True)
class KnownBank:
    slug: str
    display_name: str
    sender_domains: tuple[str, ...]
    subject_words: tuple[str, ...]
    aliases: tuple[str, ...]


BANK_CATALOG: tuple[KnownBank, ...] = (
    KnownBank(
        slug="bci",
        display_name="BCI",
        sender_domains=("bci.cl", "mail.bci.cl"),
        subject_words=("estado de cuenta", "cartola"),
        aliases=("bci", "banco bci", "banco de credito e inversiones"),
    ),
    KnownBank(
        slug="falabella",
        display_name="Banco Falabella",
        sender_domains=("bancofalabella.cl", "cmrfalabella.cl", "falabella.cl"),
        subject_words=("estado de cuenta", "cmr"),
        aliases=("falabella", "banco falabella", "cmr", "cmr falabella"),
    ),
)


def resolve(bank_name: str) -> KnownBank:
    normalized_name = _normalize(bank_name)
    for bank in BANK_CATALOG:
        if normalized_name == bank.slug or normalized_name in bank.aliases:
            return bank
    return KnownBank(
        slug=_slug(normalized_name),
        display_name=bank_name.strip(),
        sender_domains=(),
        subject_words=GENERIC_SUBJECT_WORDS,
        aliases=(normalized_name,),
    )


def by_slug(slug: str) -> KnownBank | None:
    return next((bank for bank in BANK_CATALOG if bank.slug == slug), None)


def _normalize(bank_name: str) -> str:
    without_accents = unicodedata.normalize("NFKD", bank_name).encode("ascii", "ignore").decode()
    return " ".join(without_accents.lower().split())


def _slug(normalized_name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", normalized_name).strip("-")
