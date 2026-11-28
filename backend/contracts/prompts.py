from enum import StrEnum


class PromptId(StrEnum):
    BELO_AGENT = "belo_agent"
    MEMORY_EXTRACTOR = "memory_extractor"
    STATEMENT_EXTRACTION = "statement_extraction"
    PASSWORD_HINT = "password_hint"
    FINANCIAL_SEMANTIC = "financial_semantic"
    FINANCIAL_EPISODIC = "financial_episodic"
    RESEARCH_AGENT = "research_agent"
    BILL_ORDER_AGENT = "bill_order_agent"
    ONBOARDING_NARRATOR = "onboarding_narrator"
    BILL_EXTRACTION = "bill_extraction"
