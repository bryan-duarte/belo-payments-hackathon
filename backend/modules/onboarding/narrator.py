import asyncio
import json
import re

from clients.llm import LlmGatewayClient
from clients.prompts import PromptsClient
from contracts.onboarding import NarratedText, OnboardingStep
from contracts.prompts import PromptId
from core.logging_config import get_logger
from modules.onboarding import templates

logger = get_logger(__name__)

NARRATION_TIMEOUT_SECONDS = 6
NUMBER_PATTERN = re.compile(r"\d+")


class Narrator:
    """Claude words the step. Any error, a slow answer or an invented number gives the template."""

    def __init__(
        self,
        llm: LlmGatewayClient,
        prompts: PromptsClient,
        language: str,
        timeout_s: float = NARRATION_TIMEOUT_SECONDS,
    ) -> None:
        self._llm = llm
        self._prompts = prompts
        self._language = language
        self._timeout_s = timeout_s

    async def narrate(self, step: OnboardingStep, facts: dict[str, object]) -> str:
        draft = templates.render(step, facts)
        facts_json = json.dumps(facts, ensure_ascii=False, default=str)
        try:
            async with asyncio.timeout(self._timeout_s):
                narrated = await self._llm.extract(
                    "main",
                    self._prompts.get_text_prompt(
                        PromptId.ONBOARDING_NARRATOR, language=self._language
                    ),
                    f"<step>{step.value}</step>\n<facts>{facts_json}</facts>\n"
                    f"<draft>{draft}</draft>",
                    NarratedText,
                )
        except Exception as error:
            logger.warning("onboarding_narration_fallback", step=step.value, error=str(error))
            return draft
        text = narrated.text.strip()
        if not text or not _numbers_come_from(text, facts_json + draft):
            logger.warning("onboarding_narration_rejected", step=step.value)
            return draft
        return text


def _numbers_come_from(text: str, source: str) -> bool:
    known_numbers = set(NUMBER_PATTERN.findall(source))
    return all(number in known_numbers for number in NUMBER_PATTERN.findall(text))
