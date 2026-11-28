from contracts.guardrails import GuardrailVerdict


class PassThroughBackend:
    async def apply(self, text: str) -> GuardrailVerdict:
        return GuardrailVerdict(allowed=True, violations=[])
