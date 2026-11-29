"""Read the bank's own instructions about the PDF password from a statement email.

Bank emails are mostly HTML, with the one useful sentence buried among tables, promotions
and legal text. Code cleans the body and keeps only the passages that talk about a password;
the model quotes the instruction; code redacts any number before it is stored or shown.
The actual password is never guessed, stored or shown here.
"""

import re
from email.utils import parseaddr
from html import unescape
from html.parser import HTMLParser

from clients.guardrails import GuardrailsClient
from clients.llm import LlmGatewayClient
from clients.prompts import PromptsClient
from contracts.prompts import PromptId
from contracts.statements import ExtractedPasswordHint, PasswordHint
from core.logging_config import get_logger

logger = get_logger(__name__)

MAX_HINT_PASSAGES_CHARS = 1_500
MAX_HINT_CHARS = 280
REDACTED = "•••"

HTML_MARKUP = re.compile(r"<\s*(html|body|div|table|td|p|br|span|head|style)\b", re.IGNORECASE)
SKIPPED_TAGS = frozenset({"style", "script", "head", "title"})
BLOCK_TAGS = frozenset(
    {"p", "div", "br", "tr", "td", "th", "li", "table", "h1", "h2", "h3", "h4", "section"}
)
PASSAGE_BREAK = re.compile(r"(?<=[.!?])\s+|\s*\|\s*|\n+")
PASSWORD_WORDS = re.compile(r"\b(clave|contrase[nñ]a|password|senha|passcode)\w*", re.IGNORECASE)
RULE_WORDS = re.compile(
    r"\b(rut|run|d[ií]gito|n[uú]mero|c[eé]dula|dni|cpf|fecha|caracteres|letras|"
    r"may[uú]scula|min[uú]scula|ceros?|puntos|guion|guiones)\w*",
    re.IGNORECASE,
)
OPEN_WORDS = re.compile(
    r"\b(abrir|abrirlo|abrirla|abre|ingresa|ingresar|utiliza|usa|archivo|pdf|documento|"
    r"cartola|estado de cuenta|adjunto)\b",
    re.IGNORECASE,
)
OPEN_VERBS = re.compile(r"\b(abrir|abrirlo|abrirla|abre|abrirlos|desbloquear)\b", re.IGNORECASE)
INSTRUCTION_START = re.compile(r"\bpara\s+(abrir|abrirlo|abrirla|abrirlos)\b", re.IGNORECASE)
WARNING_WORDS = re.compile(r"\b(nunca|jam[aá]s|never)\b", re.IGNORECASE)
CHILE_RUT = re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}\s*-\s*[\dkK]\b")
LONG_NUMBER = re.compile(r"\d[\d.\-\s]{2,}\d")
SPACES = re.compile(r"[ \t ⁠]+")


class _TextCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skipping = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in SKIPPED_TAGS:
            self._skipping += 1
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIPPED_TAGS:
            self._skipping = max(self._skipping - 1, 0)
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skipping:
            self.parts.append(data)


def sender_identity(sender: str) -> tuple[str, str | None]:
    """The sender's lowercase address and display name, from a From header."""
    name, address = parseaddr(sender)
    return (address or sender).strip().lower(), name.strip() or None


def email_text(body: str) -> str:
    """The readable text of an email body, whether it came as HTML or plain text."""
    if HTML_MARKUP.search(body):
        collector = _TextCollector()
        collector.feed(body)
        collector.close()
        body = "".join(collector.parts)
    lines = (SPACES.sub(" ", unescape(line)).strip() for line in body.splitlines())
    return "\n".join(line for line in lines if line)


def password_passages(text: str) -> list[str]:
    """The sentences about the PDF password, without the usual "we never ask" warnings.

    Some banks never say "clave": "Para abrir tu Cartola ingresa tu RUT..." also counts.
    """
    passages = []
    for passage in PASSAGE_BREAK.split(text):
        cleaned = passage.strip(" *_|")
        if not cleaned or not _about_the_password(cleaned):
            continue
        if WARNING_WORDS.search(cleaned):
            continue
        if cleaned not in passages:
            passages.append(cleaned)
    return passages


def _about_the_password(passage: str) -> bool:
    if PASSWORD_WORDS.search(passage):
        return True
    return bool(OPEN_VERBS.search(passage) and RULE_WORDS.search(passage))


def redact(text: str) -> str:
    """Hide anything that looks like a RUT, a card number or another long number."""
    without_ruts = CHILE_RUT.sub(REDACTED, text)
    return LONG_NUMBER.sub(
        lambda match: (
            REDACTED if sum(char.isdigit() for char in match.group()) >= 4 else match.group()
        ),
        without_ruts,
    )


def fallback_rule(passages: list[str]) -> str | None:
    """The bank's own sentence, when it both opens the PDF and describes the password."""
    for passage in passages:
        if RULE_WORDS.search(passage) and OPEN_WORDS.search(passage):
            return _short(redact(_from_the_instruction(passage)))
    return None


def _from_the_instruction(passage: str) -> str:
    """Drop the lead-in before "Para abrir...", as in "Adjunto tu estado de cuenta. Para abrir"."""
    opening = INSTRUCTION_START.search(passage)
    if opening is None or opening.start() == 0:
        return passage
    rest = passage[opening.start() :]
    return rest[0].upper() + rest[1:]


async def password_hint(
    guardrails: GuardrailsClient,
    llm: LlmGatewayClient,
    prompts: PromptsClient,
    email_body: str,
) -> PasswordHint | None:
    passages = password_passages(email_text(email_body))
    if not passages:
        return None
    excerpt = "\n".join(passages)[:MAX_HINT_PASSAGES_CHARS]
    verdict = await guardrails.check_content(excerpt)
    if not verdict.allowed:
        logger.warning(
            "password_hint_blocked", codes=[violation.code for violation in verdict.violations]
        )
        return None
    try:
        extracted = await llm.extract(
            "main",
            prompts.get_text_prompt(PromptId.PASSWORD_HINT),
            f"<email>\n{excerpt}\n</email>",
            ExtractedPasswordHint,
        )
    except Exception:
        logger.warning("password_hint_extraction_failed", exc_info=True)
        extracted = ExtractedPasswordHint()
    rule = _short(redact(extracted.rule)) if extracted.rule else fallback_rule(passages)
    expected_format = (
        _short(redact(extracted.expected_format)) if extracted.expected_format else None
    )
    if rule is None and expected_format is None:
        return None
    return PasswordHint(rule=rule, expected_format=expected_format)


def _short(text: str) -> str:
    text = text.strip()
    if len(text) <= MAX_HINT_CHARS:
        return text
    return text[: MAX_HINT_CHARS - 1].rstrip() + "…"
