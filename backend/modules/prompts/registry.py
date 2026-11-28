from modules.prompts.base import Prompt
from modules.prompts.belo_agent import BeloAgentPrompt

PROMPTS: tuple[Prompt, ...] = (BeloAgentPrompt(),)
