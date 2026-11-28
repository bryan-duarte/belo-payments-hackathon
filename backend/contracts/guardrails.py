from contracts._base import StrictModel


class GuardrailCheckRequest(StrictModel):
    context: str


class GuardrailViolation(StrictModel):
    code: str
    message: str
    probability: float


class GuardrailVerdict(StrictModel):
    allowed: bool
    violations: list[GuardrailViolation] = []
