from modules.prompts.base import Prompt
from modules.prompts.belo_agent import BeloAgentPrompt
from modules.prompts.memory_extractor import MemoryExtractorPrompt
from modules.prompts.password_hint import PasswordHintPrompt
from modules.prompts.statement_extraction import StatementExtractionPrompt

PROMPTS: tuple[Prompt, ...] = (
    BeloAgentPrompt(),
    MemoryExtractorPrompt(),
    StatementExtractionPrompt(),
    PasswordHintPrompt(),
)
