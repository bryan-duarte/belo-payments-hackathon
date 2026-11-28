from contracts.guardrails import GuardrailVerdict


class PassThroughBackend:
    async def apply(self, text: str, predicates: tuple[str, ...] = ()) -> GuardrailVerdict:
        return GuardrailVerdict(allowed=True, violations=[])
