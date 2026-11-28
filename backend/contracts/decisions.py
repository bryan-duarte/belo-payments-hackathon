from contracts._base import StrictModel


class DecisionInput(StrictModel):
    text: str | None = None
    data: dict[str, object] | None = None
    context: str | None = None


class PredicateQuestion(StrictModel):
    name: str
    instructions: str


class ChoiceOption(StrictModel):
    value: str
    description: str | None = None


class ChoiceQuestion(StrictModel):
    name: str
    instructions: str
    choices: list[ChoiceOption]


class ScoreLevel(StrictModel):
    label: str
    description: str | None = None


class ScoreQuestion(StrictModel):
    """Levels are ordered from lowest to highest; the answer is the index of the chosen level."""

    name: str
    instructions: str
    levels: list[ScoreLevel]


DecisionQuestion = PredicateQuestion | ChoiceQuestion | ScoreQuestion


class PredicateAnswer(StrictModel):
    probability: float


class ChoiceAnswer(StrictModel):
    choice: str
    confidence: float


class ScoreAnswer(StrictModel):
    score: float
    confidence: float


class DecisionAnswers(StrictModel):
    """A refused or missing answer is None. Callers pick the default that is safe when wrong."""

    answers: dict[str, PredicateAnswer | ChoiceAnswer | ScoreAnswer | None]

    def probability(self, name: str, default: float) -> float:
        answer = self.answers.get(name)
        return answer.probability if isinstance(answer, PredicateAnswer) else default

    def choice(self, name: str, min_confidence: float) -> str | None:
        answer = self.answers.get(name)
        if isinstance(answer, ChoiceAnswer) and answer.confidence >= min_confidence:
            return answer.choice
        return None

    def score(self, name: str, default: float) -> float:
        answer = self.answers.get(name)
        return answer.score if isinstance(answer, ScoreAnswer) else default
