from clients.guardrails import GuardrailsClient
from clients.llm import LlmGatewayClient
from clients.prompts import PromptsClient
from contracts.prompts import PromptId
from contracts.statements import ExtractedPasswordHint, PasswordHint
from core.logging_config import get_logger

logger = get_logger(__name__)

MAX_HINT_BODY_CHARS = 4_000


async def password_hint(
    guardrails: GuardrailsClient,
    llm: LlmGatewayClient,
    prompts: PromptsClient,
    email_body: str,
) -> PasswordHint | None:
    body_excerpt = email_body[:MAX_HINT_BODY_CHARS]
    if not body_excerpt.strip():
        return None
    verdict = await guardrails.check_content(body_excerpt)
    if not verdict.allowed:
        logger.warning(
            "password_hint_blocked", codes=[violation.code for violation in verdict.violations]
        )
        return None
    extracted = await llm.extract(
        "main",
        prompts.get_text_prompt(PromptId.PASSWORD_HINT),
        f"<email>\n{body_excerpt}\n</email>",
        ExtractedPasswordHint,
    )
    if extracted.rule is None and extracted.expected_format is None:
        return None
    return PasswordHint(rule=extracted.rule, expected_format=extracted.expected_format)
