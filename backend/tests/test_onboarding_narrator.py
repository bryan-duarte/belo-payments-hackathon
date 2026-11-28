import asyncio

from clients.prompts import PromptsClient
from contracts.onboarding import NarratedText, OnboardingStep
from modules.onboarding import Narrator
from modules.onboarding.templates import render
from modules.prompts import PROMPTS, PromptsService
from tests.fake_onboarding import OfflineLlm

FACTS: dict[str, object] = {"transactions": 42, "facts_new": 3}
PROMPTS_CLIENT = PromptsClient(PromptsService(PROMPTS))


class ScriptedLlm:
    def __init__(self, text: str, delay_s: float = 0) -> None:
        self.text = text
        self.delay_s = delay_s

    async def extract(self, *args: object, **kwargs: object) -> NarratedText:
        await asyncio.sleep(self.delay_s)
        return NarratedText(text=self.text)


async def test_without_the_llm_key_the_narrator_returns_the_template() -> None:
    narrator = Narrator(OfflineLlm(), PROMPTS_CLIENT, "es")  # type: ignore[arg-type]
    text = await narrator.narrate(OnboardingStep.ANALYZE, FACTS)
    assert text == render(OnboardingStep.ANALYZE, FACTS)
    assert "42" in text


async def test_the_narrator_keeps_a_text_that_uses_only_known_numbers() -> None:
    narrated = "Revisé 42 movimientos de tus tarjetas."
    narrator = Narrator(ScriptedLlm(narrated), PROMPTS_CLIENT, "es")  # type: ignore[arg-type]
    assert await narrator.narrate(OnboardingStep.ANALYZE, FACTS) == narrated


async def test_an_invented_number_or_a_slow_answer_gives_the_template() -> None:
    invented = Narrator(ScriptedLlm("Gastas 900 al mes."), PROMPTS_CLIENT, "es")  # type: ignore[arg-type]
    slow = Narrator(
        ScriptedLlm("Hola.", delay_s=1),
        PROMPTS_CLIENT,
        "es",
        timeout_s=0.05,  # type: ignore[arg-type]
    )
    template = render(OnboardingStep.ANALYZE, FACTS)
    assert await invented.narrate(OnboardingStep.ANALYZE, FACTS) == template
    assert await slow.narrate(OnboardingStep.ANALYZE, FACTS) == template
