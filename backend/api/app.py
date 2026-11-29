from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial
from uuid import UUID, uuid4

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.routers import api_router
from container import Clients, build_clients
from core.background import ExecutionRegistry
from core.config import CorsSettings, Settings
from core.db import Checkpointers, build_pools
from core.logging_config import configure_logging, get_logger
from modules.advisor.errors import SuggestionNotFoundError, SuggestionStateError
from modules.agent.errors import RunNotFoundError, RunNotLiveError
from modules.auth.errors import InvalidCredentialsError
from modules.belo_gateway.errors import BeloUnavailableError, CardNotFoundError
from modules.calendar.errors import (
    CalendarItemNotFoundError,
    CalendarItemStateError,
    PlannedDateOutOfRangeError,
)
from modules.demo_access.errors import OpenSignupDisabledError
from modules.financial_memory.errors import MemoryGenerationError
from modules.guardrails.errors import GuardrailRejectionError
from modules.mail_gateway.errors import (
    GmailAlreadyConnectedError,
    GmailNotConnectedError,
    GmailProviderError,
    WebhookSignatureError,
)
from modules.memory.errors import MemoryNotFoundError
from modules.onboarding.errors import FormNotOpenError, OnboardingStepError, UnofferedBankError
from modules.payments.errors import OperationNotFoundError, OperationStateError
from modules.policy.errors import PolicyVersionConflictError
from modules.statements.errors import (
    StatementNotFoundError,
    StatementNotRetryableError,
    StatementParseError,
    StatementTooLargeError,
    UnknownBankError,
    WrongPdfPasswordError,
)
from modules.webhooks.errors import InvalidWebhookUrlError, WebhookNotFoundError
from modules.whatsapp_gateway.errors import (
    WhatsAppPhoneInvalidError,
    WhatsAppPhoneTakenError,
    WhatsAppSignatureError,
)

logger = get_logger(__name__)

SUBMITTED_VALUE_ERROR_FIELDS = frozenset({"input", "ctx"})
WEBHOOK_DISPATCHER_TASK_ID = UUID("00000000-0000-0000-0000-00000000a066")
CALENDAR_DISPATCHER_TASK_ID = UUID("00000000-0000-0000-0000-00000000ca1e")

DOMAIN_ERROR_RESPONSES: dict[type[Exception], tuple[int, str]] = {
    InvalidCredentialsError: (status.HTTP_401_UNAUTHORIZED, "invalid credentials"),
    OpenSignupDisabledError: (status.HTTP_404_NOT_FOUND, "nickname sign-up is off"),
    OperationNotFoundError: (status.HTTP_404_NOT_FOUND, "operation not found"),
    RunNotFoundError: (status.HTTP_404_NOT_FOUND, "run not found"),
    RunNotLiveError: (status.HTTP_409_CONFLICT, "run already finished"),
    OperationStateError: (status.HTTP_409_CONFLICT, "operation is not awaiting approval"),
    CardNotFoundError: (status.HTTP_404_NOT_FOUND, "card not found"),
    PolicyVersionConflictError: (status.HTTP_409_CONFLICT, "policy changed, reload and retry"),
    SuggestionNotFoundError: (status.HTTP_404_NOT_FOUND, "suggestion not found"),
    SuggestionStateError: (status.HTTP_409_CONFLICT, "suggestion is no longer open"),
    MemoryNotFoundError: (status.HTTP_404_NOT_FOUND, "memory not found"),
    WebhookNotFoundError: (status.HTTP_404_NOT_FOUND, "webhook not found"),
    BeloUnavailableError: (status.HTTP_502_BAD_GATEWAY, "belo is unavailable, try again"),
    WhatsAppPhoneInvalidError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "phone must be in international format, like +56912345678",
    ),
    WhatsAppPhoneTakenError: (status.HTTP_409_CONFLICT, "phone is registered to another user"),
    WhatsAppSignatureError: (status.HTTP_401_UNAUTHORIZED, "invalid webhook signature"),
    GmailNotConnectedError: (status.HTTP_404_NOT_FOUND, "gmail connection not found"),
    GmailAlreadyConnectedError: (status.HTTP_409_CONFLICT, "gmail is already connected"),
    GmailProviderError: (status.HTTP_502_BAD_GATEWAY, "gmail is unavailable, try again"),
    WebhookSignatureError: (status.HTTP_401_UNAUTHORIZED, "invalid webhook signature"),
    UnknownBankError: (status.HTTP_404_NOT_FOUND, "bank not found"),
    StatementNotFoundError: (status.HTTP_404_NOT_FOUND, "statement not found"),
    StatementNotRetryableError: (status.HTTP_409_CONFLICT, "statement is not waiting for a retry"),
    WrongPdfPasswordError: (status.HTTP_422_UNPROCESSABLE_CONTENT, "wrong pdf password"),
    StatementParseError: (status.HTTP_422_UNPROCESSABLE_CONTENT, "the file is not a readable pdf"),
    StatementTooLargeError: (status.HTTP_413_CONTENT_TOO_LARGE, "the pdf is too large"),
    MemoryGenerationError: (status.HTTP_503_SERVICE_UNAVAILABLE, "financial memory failed"),
    CalendarItemNotFoundError: (status.HTTP_404_NOT_FOUND, "calendar item not found"),
    CalendarItemStateError: (status.HTTP_409_CONFLICT, "calendar item cannot do that now"),
    PlannedDateOutOfRangeError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "the planned date must be between today and the due date",
    ),
    FormNotOpenError: (status.HTTP_409_CONFLICT, "this form is not open"),
    OnboardingStepError: (status.HTTP_409_CONFLICT, "onboarding cannot take that answer now"),
    UnofferedBankError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "choose one of the banks this form offers",
    ),
}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()
    configure_logging(settings.log_format)
    pools = build_pools(settings.db)
    checkpointers = Checkpointers(settings.db)
    await checkpointers.open()
    logger.info("db_pools_ready", databases=["product", "agent", "audit"])
    registry = ExecutionRegistry()
    clients: Clients | None = None
    try:
        app.state.settings = settings
        clients = await build_clients(settings, pools, checkpointers, registry)
        await clients.realtime.start()
        await clients.payments.reconcile_unfinished()
        await clients.agent.sweep_orphans()
        registry.spawn(uuid4(), clients.audit.run_relay())
        registry.spawn(WEBHOOK_DISPATCHER_TASK_ID, clients.webhooks.run_dispatcher())
        if settings.calendar.enabled:
            registry.spawn(CALENDAR_DISPATCHER_TASK_ID, clients.calendar.run_dispatcher())
        await clients.belo_connection.sweep_expired_states()
        await clients.statements.sweep_unfinished()
        await clients.onboarding.sweep_interrupted()
        app.state.clients = clients
        clients.advisor.start_schedule()
        logger.info("backend_started", realtime_backend=settings.realtime.backend)
        yield
    finally:
        if clients is not None:
            clients.advisor.stop_schedule()
        await registry.shutdown()
        if clients is not None:
            await clients.realtime.stop()
        await checkpointers.close()
        await pools.dispose()
        logger.info("backend_stopped")


def create_app() -> FastAPI:
    app = FastAPI(title="Belo Agent API", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=CorsSettings().origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_exception_handler(RequestValidationError, _reject_invalid_request)
    app.add_exception_handler(GuardrailRejectionError, _reject_unsafe_input)
    app.add_exception_handler(InvalidWebhookUrlError, _reject_invalid_webhook_url)
    for error_type, (status_code, detail) in DOMAIN_ERROR_RESPONSES.items():
        app.add_exception_handler(error_type, partial(_reject_domain_error, status_code, detail))
    app.include_router(api_router)
    return app


def _reject_domain_error(
    status_code: int, detail: str, request: Request, error: Exception
) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"detail": detail})


def _reject_invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    errors_without_submitted_values = [
        {
            field: detail
            for field, detail in field_error.items()
            if field not in SUBMITTED_VALUE_ERROR_FIELDS
        }
        for field_error in error.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": jsonable_encoder(errors_without_submitted_values)},
    )


def _reject_invalid_webhook_url(request: Request, error: InvalidWebhookUrlError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": str(error)}
    )


def _reject_unsafe_input(request: Request, error: GuardrailRejectionError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"violations": [violation.model_dump() for violation in error.verdict.violations]},
    )


app = create_app()
