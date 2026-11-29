import re
import unicodedata
from dataclasses import dataclass

# Countries the onboarding catalog appends to a shared label, as in "Santander México".
COUNTRY_SUFFIXES = (
    "argentina",
    "bolivia",
    "brasil",
    "canada",
    "chile",
    "colombia",
    "costa rica",
    "ecuador",
    "el salvador",
    "estados unidos",
    "guatemala",
    "honduras",
    "mexico",
    "nicaragua",
    "panama",
    "paraguay",
    "peru",
    "puerto rico",
    "republica dominicana",
    "uruguay",
    "venezuela",
)
# Words that name no bank on their own, so a search for them alone would match any bank.
GENERIC_NAME_WORDS = frozenset(
    {"banco", "bank", "de", "del", "la", "el", "the", "of", "tarjeta", "financial", "credito"}
    | {country for country in COUNTRY_SUFFIXES if " " not in country}
)
MIN_SEARCH_NAME_CHARS = 3


@dataclass(frozen=True)
class KnownBank:
    """A bank and what helps find its statements in Gmail.

    sender_domains are hints, never a filter: statements are also searched by the bank's
    name, because many banks send them through a third-party mailer (BCI uses
    eeccvirtual.cl, for example).
    """

    slug: str
    display_name: str
    sender_domains: tuple[str, ...]
    aliases: tuple[str, ...]


BANK_CATALOG: tuple[KnownBank, ...] = (
    KnownBank(
        slug="bci",
        display_name="BCI",
        sender_domains=("eeccvirtual.cl", "bci.cl", "mail.bci.cl"),
        aliases=("bci", "banco bci", "banco de credito e inversiones"),
    ),
    KnownBank(
        slug="falabella",
        display_name="Banco Falabella",
        sender_domains=("bancofalabella.cl", "cmr.cl", "cmrfalabella.cl", "falabella.cl"),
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
        aliases=(normalized_name,),
    )


def by_slug(slug: str) -> KnownBank | None:
    return next((bank for bank in BANK_CATALOG if bank.slug == slug), None)


def search_names(bank: KnownBank) -> tuple[str, ...]:
    """The names to look for in a statement email: the full name, without its country
    suffix, or its brand word ("Falabella" for "Banco Falabella"), shortest first wins."""
    names: list[str] = []
    accented_name = " ".join(bank.display_name.lower().split())
    for name in (_normalize(bank.display_name), accented_name, *bank.aliases):
        without_country = _without_country(name)
        brand_words = [word for word in without_country.split() if word not in GENERIC_NAME_WORDS]
        brand = brand_words[0] if len(brand_words) == 1 else ""
        for candidate in (name, without_country, brand):
            if len(candidate) >= MIN_SEARCH_NAME_CHARS and candidate not in names:
                names.append(candidate)
    # Gmail matches a name inside a longer one, and it stops parsing a query with too many
    # terms (it then returns unrelated mail), so the longer names are left out.
    return tuple(name for name in names if not any(_contains(name, other) for other in names))


def _contains(name: str, other: str) -> bool:
    return name != other and f" {other} " in f" {name} "


def _without_country(name: str) -> str:
    """Drop a country suffix, unless the country is the bank's own name ("Banco de Chile")."""
    for country in COUNTRY_SUFFIXES:
        rest = name.removesuffix(f" {country}")
        if rest != name and any(word not in GENERIC_NAME_WORDS for word in rest.split()):
            return rest
    return name


def _normalize(bank_name: str) -> str:
    without_accents = unicodedata.normalize("NFKD", bank_name).encode("ascii", "ignore").decode()
    return " ".join(without_accents.lower().split())


def _slug(normalized_name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", normalized_name).strip("-")
