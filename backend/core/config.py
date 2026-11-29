from typing import Literal, Self

from cryptography.fernet import Fernet
from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILES = ("../.env", ".env")
BELO_WRITE_SCOPES = (
    "cards:write",
    "payments:write",
    "pix:write",
    "swaps:execute",
    "transfers:initiate",
    "vaults:write",
    "end-users:write",
)


def _area(area: str) -> SettingsConfigDict:
    return SettingsConfigDict(
        env_prefix=f"BELO_{area}__", env_file=ENV_FILES, extra="ignore", frozen=True
    )


class DbSettings(BaseSettings):
    model_config = _area("DB")

    product_url: str
    agent_url: str
    audit_url: str
    audit_admin_url: str
    pool_size: int = Field(default=10, ge=1)
    max_overflow: int = Field(default=10, ge=0)
    checkpointer_pool_size: int = Field(default=5, ge=1)


class JwtSettings(BaseSettings):
    model_config = _area("JWT")

    secret: SecretStr
    algorithm: str = "HS256"
    expire_minutes: int = Field(default=60, ge=1)


class LlmSettings(BaseSettings):
    model_config = _area("LLM")

    anthropic_api_key: SecretStr
    model: str = "claude-sonnet-5-5"
    agent_model: str | None = None
    max_tokens: int = Field(default=8192, ge=1)
    timeout_s: float = Field(default=120, gt=0)
    max_retries: int = Field(default=2, ge=0)


class GuardrailsSettings(BaseSettings):
    model_config = _area("GUARDRAILS")

    enforce: bool = True
    backend: Literal["openai_decisions", "pass_through"] = "openai_decisions"
    openai_api_key: SecretStr | None = None
    model: str = "gpt-6-luna"
    block_threshold: float = Field(default=0.7, ge=0, le=1)
    max_chunk_chars: int = Field(default=8000, ge=1)

    @model_validator(mode="after")
    def _require_openai_key_for_decisions_backend(self) -> Self:
        needs_openai_key = self.enforce and self.backend == "openai_decisions"
        if needs_openai_key and self.openai_api_key is None:
            raise ValueError(
                "BELO_GUARDRAILS__OPENAI_API_KEY is required when the openai_decisions "
                "backend is enforced"
            )
        return self


class MemorySettings(BaseSettings):
    model_config = _area("MEMORY")

    backend: Literal["openai_decisions", "off"] = "openai_decisions"
    openai_api_key: SecretStr | None = None
    model: str = "gpt-6-luna"
    remember_threshold: float = Field(default=0.6, ge=0, le=1)
    secret_threshold: float = Field(default=0.3, ge=0, le=1)
    verify_threshold: float = Field(default=0.7, ge=0, le=1)
    recall_limit: int = Field(default=8, ge=0, le=50)


class AgentSettings(BaseSettings):
    model_config = _area("AGENT")

    run_timeout_s: float = Field(default=120, gt=0)
    max_tool_calls: int = Field(default=15, ge=1)
    max_model_calls: int = Field(default=15, ge=1)


class AdvisorSettings(BaseSettings):
    model_config = _area("ADVISOR")

    schedule_enabled: bool = True
    daily_hour_utc: int = Field(default=12, ge=0, le=23)
    daily_minute_utc: int = Field(default=0, ge=0, le=59)
    window_days: int = Field(default=60, ge=7, le=90)
    upcoming_bill_days: int = Field(default=7, ge=1, le=30)


class AuditSettings(BaseSettings):
    model_config = _area("AUDIT")

    relay_interval_s: float = Field(default=2.0, gt=0)
    relay_batch_size: int = Field(default=100, ge=1)
    verify_batch_size: int = Field(default=500, ge=1)


class WebhookSettings(BaseSettings):
    model_config = _area("WEBHOOKS")

    max_attempts: int = Field(default=4, ge=1)
    retry_backoff_s: tuple[float, ...] = (10, 60, 300)
    request_timeout_s: float = Field(default=5, gt=0)
    poll_interval_s: float = Field(default=2, gt=0)
    batch_size: int = Field(default=20, ge=1)
    allow_insecure_urls: bool = False
    user_agent: str = "Kalendium-Webhooks/1.0"

    @model_validator(mode="after")
    def _backoff_covers_every_retry(self) -> Self:
        if len(self.retry_backoff_s) < self.max_attempts - 1:
            raise ValueError("retry_backoff_s needs one delay per retry (max_attempts - 1)")
        return self


class CorsSettings(BaseSettings):
    model_config = _area("CORS")

    origins: list[str] = ["http://localhost:3000"]


class DemoSettings(BaseSettings):
    model_config = _area("DEMO")

    user_email: str = "demo@belo.dev"
    user_password: SecretStr | None = None
    open_signup: bool = False
    mode_enabled: bool = True
    """Shows the login button that opens a fresh account with simulated connections."""


class RealtimeSettings(BaseSettings):
    model_config = _area("REALTIME")

    backend: Literal["memory", "postgres"] = "postgres"
    retention_hours: int = Field(default=24, ge=1)


class BeloSettings(BaseSettings):
    model_config = _area("BELO")

    mcp_url: str = "https://b2b.belo.app/mcp"
    api_public_url: str = "http://localhost:8000"
    console_url: str = "http://localhost:3000"
    app_url: str = "https://belo.app"
    token_key: SecretStr
    client_name: str = "Belo Payments Agent"
    operate_scopes: list[str] = list(BELO_WRITE_SCOPES)
    http_timeout_s: float = Field(default=15, gt=0)
    connect_state_ttl_s: int = Field(default=600, ge=60)

    @model_validator(mode="after")
    def _require_fernet_token_key(self) -> Self:
        try:
            Fernet(self.token_key.get_secret_value().encode())
        except ValueError as invalid_key:
            raise ValueError(
                "BELO_BELO__TOKEN_KEY must be a Fernet key: "
                'python -c "from cryptography.fernet import Fernet; '
                'print(Fernet.generate_key().decode())"'
            ) from invalid_key
        return self

    @property
    def callback_url(self) -> str:
        return f"{self.api_public_url.rstrip('/')}/belo/oauth/callback"


class ComposioSettings(BaseSettings):
    model_config = _area("COMPOSIO")

    api_key: SecretStr | None = None
    webhook_secret: SecretStr | None = None
    gmail_auth_config_id: str = ""
    gmail_toolkit_version: str = "20261015_00"
    callback_url: str = "http://localhost:3000/onboarding/gmail/callback"
    trigger_label: str = "INBOX"


class PdfParserSettings(BaseSettings):
    model_config = _area("PDF_PARSER")

    max_concurrency: int = Field(default=4, ge=1, le=16)
    timeout_s: float = Field(default=60.0, gt=0)


class TavilySettings(BaseSettings):
    model_config = _area("TAVILY")

    api_key: SecretStr | None = None
    mcp_url: str = "https://mcp.tavily.com/mcp/"


class DecisionsSettings(BaseSettings):
    model_config = _area("DECISIONS")

    openai_api_key: SecretStr | None = None
    model: str = "gpt-6-luna"
    timeout_s: float = Field(default=20, gt=0)


class KapsoSettings(BaseSettings):
    model_config = _area("KAPSO")

    api_key: SecretStr | None = None
    webhook_secret: SecretStr | None = None
    base_url: str = "https://api.kapso.ai"
    sandbox_phone_number_id: str = ""
    sandbox_display_number: str = ""
    # Kapso sandbox sessions (activation codes) live on the app API, not the platform API.
    sandbox_api_url: str = "https://app.kapso.ai/api/v1"
    sandbox_agent_id: str = ""
    # Own WhatsApp Business numbers (Kapso setup link + Meta signup).
    # webhook_url is this backend's public POST /webhooks/whatsapp; empty hides the option.
    webhook_url: str = ""
    # Where Kapso sends the user after the Meta signup. Empty uses BELO_BELO__CONSOLE_URL.
    callback_url: str = ""


class CalendarSettings(BaseSettings):
    model_config = _area("CALENDAR")

    enabled: bool = True
    timezone: str = "America/Santiago"
    poll_interval_s: float = Field(default=30, gt=0)
    lease_s: int = Field(default=600, ge=60)
    research_max_items: int = Field(default=6, ge=0, le=20)
    pay_buffer_days: int = Field(default=2, ge=0, le=10)


class OnboardingSettings(BaseSettings):
    model_config = _area("ONBOARDING")

    statement_months: int = Field(default=12, ge=1, le=12)
    max_pdf_bytes: int = Field(default=10_000_000, gt=0)
    language: str = "es"


class Settings(BaseSettings):
    model_config = _area("APP")

    db: DbSettings = Field(default_factory=DbSettings)
    jwt: JwtSettings = Field(default_factory=JwtSettings)
    llm: LlmSettings = Field(default_factory=LlmSettings)
    guardrails: GuardrailsSettings = Field(default_factory=GuardrailsSettings)
    agent: AgentSettings = Field(default_factory=AgentSettings)
    advisor: AdvisorSettings = Field(default_factory=AdvisorSettings)
    audit: AuditSettings = Field(default_factory=AuditSettings)
    memory: MemorySettings = Field(default_factory=MemorySettings)
    cors: CorsSettings = Field(default_factory=CorsSettings)
    webhooks: WebhookSettings = Field(default_factory=WebhookSettings)
    demo: DemoSettings = Field(default_factory=DemoSettings)
    realtime: RealtimeSettings = Field(default_factory=RealtimeSettings)
    belo: BeloSettings = Field(default_factory=BeloSettings)
    composio: ComposioSettings = Field(default_factory=ComposioSettings)
    pdf_parser: PdfParserSettings = Field(default_factory=PdfParserSettings)
    tavily: TavilySettings = Field(default_factory=TavilySettings)
    decisions: DecisionsSettings = Field(default_factory=DecisionsSettings)
    kapso: KapsoSettings = Field(default_factory=KapsoSettings)
    calendar: CalendarSettings = Field(default_factory=CalendarSettings)
    onboarding: OnboardingSettings = Field(default_factory=OnboardingSettings)
    log_format: Literal["console", "json"] = "console"
