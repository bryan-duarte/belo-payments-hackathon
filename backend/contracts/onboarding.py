from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints

from contracts._base import ApiModel, StrictModel
from contracts.statements import (
    MAX_UPLOAD_BANKS,
    MAX_UPLOAD_FILES,
    SenderPasswordHint,
    StatementUpload,
)

BANK_NAME_MAX_LENGTH = 64
PHONE_MAX_LENGTH = 32
PASSWORD_MAX_LENGTH = 128
MAX_CHOSEN_BANKS = 10


class OnboardingStep(StrEnum):
    WELCOME = "welcome"
    CONNECT_GMAIL = "connect_gmail"
    BANKS = "banks"
    DISCOVER = "discover"
    PASSWORDS = "passwords"
    ANALYZE = "analyze"
    PLAN = "plan"
    WHATSAPP = "whatsapp"
    DONE = "done"


class OnboardingStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


MessageRole = Literal["agent", "user", "system"]
MessageKind = Literal["text", "form", "progress", "summary"]


class OnboardingBank(StrictModel):
    slug: str
    display_name: str
    skipped: bool = False


class GmailConnectForm(StrictModel):
    kind: Literal["gmail_connect"] = "gmail_connect"


class BankChoice(StrictModel):
    """`label` is shown inside its country; `value` is the unique name the answer sends."""

    label: str
    value: str


class BankCountry(StrictModel):
    code: str
    name: str
    banks: list[BankChoice]
    digital: list[BankChoice]


class BankSelectForm(StrictModel):
    kind: Literal["bank_select"] = "bank_select"
    options: list[str]
    allow_other: bool
    allow_upload: bool
    countries: list[BankCountry] = Field(default_factory=list)
    default_countries: list[str] = Field(default_factory=list)
    max_banks: int = MAX_CHOSEN_BANKS


class PasswordForm(StrictModel):
    kind: Literal["password"] = "password"
    bank_slug: str
    bank_name: str
    hint: str | None
    expected_format: str | None
    allow_skip: bool
    hints: list[SenderPasswordHint] = Field(default_factory=list)


class UploadForm(StrictModel):
    """`countries` lists the catalog banks a row can add besides `bank_options`."""

    kind: Literal["upload"] = "upload"
    bank_options: list[str]
    countries: list[BankCountry] = Field(default_factory=list)
    max_banks: int = MAX_UPLOAD_BANKS
    max_files: int = MAX_UPLOAD_FILES


class UploadOptions(ApiModel):
    countries: list[BankCountry]
    default_countries: list[str]
    max_banks: int
    max_files: int


class WhatsAppForm(StrictModel):
    kind: Literal["whatsapp_phone"] = "whatsapp_phone"
    sandbox_number: str
    optional: bool


class RetryForm(StrictModel):
    kind: Literal["retry"] = "retry"


FormSpec = Annotated[
    GmailConnectForm | BankSelectForm | PasswordForm | UploadForm | WhatsAppForm | RetryForm,
    Field(discriminator="kind"),
]
FormKind = Literal["gmail_connect", "bank_select", "password", "upload", "whatsapp_phone", "retry"]


class OnboardingMessage(ApiModel):
    seq: int
    role: MessageRole
    kind: MessageKind
    text: str | None
    form_id: UUID | None
    form: FormSpec | None
    answered: bool
    data: dict[str, object] | None
    created_at: datetime


class OnboardingSession(StrictModel):
    owner_id: UUID
    step: OnboardingStep
    status: OnboardingStatus
    banks: list[OnboardingBank]
    started_at: datetime
    completed_at: datetime | None


class OnboardingView(ApiModel):
    step: OnboardingStep
    status: OnboardingStatus
    messages: list[OnboardingMessage]


class GmailConnectAnswer(ApiModel):
    kind: Literal["gmail_connect"]
    connected: bool


class BankSelectAnswer(ApiModel):
    kind: Literal["bank_select"]
    banks: list[
        Annotated[
            str,
            StringConstraints(strip_whitespace=True, min_length=1, max_length=BANK_NAME_MAX_LENGTH),
        ]
    ] = Field(min_length=1, max_length=MAX_CHOSEN_BANKS)


class PasswordAnswer(ApiModel):
    kind: Literal["password"]
    password: SecretStr | None = Field(default=None, max_length=PASSWORD_MAX_LENGTH)
    skip: bool = False


class WhatsAppAnswer(ApiModel):
    kind: Literal["whatsapp_phone"]
    phone: str | None = Field(default=None, max_length=PHONE_MAX_LENGTH)
    skip: bool = False


class RetryAnswer(ApiModel):
    kind: Literal["retry"]


FormAnswer = Annotated[
    GmailConnectAnswer | BankSelectAnswer | PasswordAnswer | WhatsAppAnswer | RetryAnswer,
    Field(discriminator="kind"),
]


class NarratedText(BaseModel):
    """Lax on purpose: the narrator model returns plain JSON."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    text: str


class BankUploads(StrictModel):
    bank: OnboardingBank
    files: list[StatementUpload]
