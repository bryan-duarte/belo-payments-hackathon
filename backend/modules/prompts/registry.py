from modules.prompts.base import Prompt
from modules.prompts.belo_agent import BeloAgentPrompt
from modules.prompts.bill_extraction import BillExtractionPrompt
from modules.prompts.bill_order_agent import BillOrderAgentPrompt
from modules.prompts.financial_episodic import FinancialEpisodicPrompt
from modules.prompts.financial_semantic import FinancialSemanticPrompt
from modules.prompts.memory_extractor import MemoryExtractorPrompt
from modules.prompts.onboarding_narrator import OnboardingNarratorPrompt
from modules.prompts.password_hint import PasswordHintPrompt
from modules.prompts.research_agent import ResearchAgentPrompt
from modules.prompts.statement_extraction import StatementExtractionPrompt

PROMPTS: tuple[Prompt, ...] = (
    BeloAgentPrompt(),
    MemoryExtractorPrompt(),
    StatementExtractionPrompt(),
    PasswordHintPrompt(),
    FinancialSemanticPrompt(),
    FinancialEpisodicPrompt(),
    ResearchAgentPrompt(),
    BillOrderAgentPrompt(),
    OnboardingNarratorPrompt(),
    BillExtractionPrompt(),
)
