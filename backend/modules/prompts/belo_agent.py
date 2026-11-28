from datetime import date

from contracts.prompts import PromptId
from modules.prompts.base import Prompt


class BeloAgentPrompt(Prompt):
    id = PromptId.BELO_AGENT

    def get_text_prompt(self, *, today: date) -> str:
        return f"You are Belo Agent. Today is {today.isoformat()}."
