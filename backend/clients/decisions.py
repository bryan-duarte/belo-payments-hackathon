from typing import TYPE_CHECKING

from contracts.decisions import DecisionAnswers, DecisionInput, DecisionQuestion

if TYPE_CHECKING:
    from modules.decisions.service import DecisionsService


class DecisionsClient:
    def __init__(self, service: "DecisionsService") -> None:
        self._service = service

    async def ask(
        self, decision_input: DecisionInput, questions: list[DecisionQuestion]
    ) -> DecisionAnswers:
        return await self._service.ask(decision_input, questions)
