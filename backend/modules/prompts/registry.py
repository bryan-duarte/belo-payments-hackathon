from modules.prompts.base import Prompt
from modules.prompts.belo_agent import BeloAgentPrompt
from modules.prompts.memory_extractor import MemoryExtractorPrompt

PROMPTS: tuple[Prompt, ...] = (BeloAgentPrompt(), MemoryExtractorPrompt())
