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
from contracts.statements import MAX_UPLOAD_BANKS, MAX_UPLOAD_FILES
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
from modules.demo_access.errors import DemoModeDisabledError, OpenSignupDisabledError
from modules.demo_mode.errors import (
    DemoGmailMissingError,
    DemoModeError,
    DemoWhatsAppMissingError,
    NotADemoAccountError,
)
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
    UploadBankLimitError,
    UploadFileLimitError,
    WrongPdfPasswordError,
)
from modules.webhooks.errors import InvalidWebhookUrlError, WebhookNotFoundError
from modules.whatsapp_gateway.errors import (
    KapsoPlatformError,
    WhatsAppBusinessUnavailableError,
    WhatsAppNotRegisteredError,
    WhatsAppPhoneInvalidError,
    WhatsAppPhoneTakenError,
    WhatsAppSetupMismatchError,
    WhatsAppSignatureError,
)

logger = get_logger(__name__)

SUBMITTED_VALUE_ERROR_FIELDS = frozenset({"input", "ctx"})
WEBHOOK_DISPATCHER_TASK_ID = UUID("00000000-0000-0000-0000-00000000a066")
CALENDAR_DISPATCHER_TASK_ID = UUID("00000000-0000-0000-0000-00000000ca1e")

DOMAIN_ERROR_RESPONSES: dict[type[Exception], tuple[int, str]] = {
    InvalidCredentialsError: (status.HTTP_401_UNAUTHORIZED, "credenciales inválidas"),
    OpenSignupDisabledError: (status.HTTP_404_NOT_FOUND, "el registro con apodo está desactivado"),
    DemoModeDisabledError: (status.HTTP_404_NOT_FOUND, "el modo demostración está desactivado"),
    NotADemoAccountError: (
        status.HTTP_403_FORBIDDEN,
        "esta acción solo existe en las cuentas de demostración",
    ),
    DemoGmailMissingError: (
        status.HTTP_409_CONFLICT,
        "primero conecta el Gmail de demostración en la bienvenida",
    ),
    DemoWhatsAppMissingError: (
        status.HTTP_409_CONFLICT,
        "primero conecta tu WhatsApp en Ajustes, WhatsApp",
    ),
    DemoModeError: (status.HTTP_422_UNPROCESSABLE_CONTENT, "esa simulación no existe"),
    OperationNotFoundError: (status.HTTP_404_NOT_FOUND, "no encontramos la operación"),
    RunNotFoundError: (status.HTTP_404_NOT_FOUND, "no encontramos la ejecución"),
    RunNotLiveError: (status.HTTP_409_CONFLICT, "la ejecución ya terminó"),
    OperationStateError: (status.HTTP_409_CONFLICT, "la operación no está esperando aprobación"),
    CardNotFoundError: (status.HTTP_404_NOT_FOUND, "no encontramos la tarjeta"),
    PolicyVersionConflictError: (
        status.HTTP_409_CONFLICT,
        "las reglas cambiaron, recarga e intenta de nuevo",
    ),
    SuggestionNotFoundError: (status.HTTP_404_NOT_FOUND, "no encontramos la sugerencia"),
    SuggestionStateError: (status.HTTP_409_CONFLICT, "la sugerencia ya no está abierta"),
    MemoryNotFoundError: (status.HTTP_404_NOT_FOUND, "no encontramos el recuerdo"),
    WebhookNotFoundError: (status.HTTP_404_NOT_FOUND, "no encontramos el webhook"),
    BeloUnavailableError: (
        status.HTTP_502_BAD_GATEWAY,
        "Belo no está disponible, intenta de nuevo",
    ),
    WhatsAppPhoneInvalidError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "el teléfono debe estar en formato internacional, como +56912345678",
    ),
    WhatsAppPhoneTakenError: (
        status.HTTP_409_CONFLICT,
        "el teléfono está registrado por otro usuario",
    ),
    WhatsAppSignatureError: (status.HTTP_401_UNAUTHORIZED, "firma del webhook inválida"),
    WhatsAppNotRegisteredError: (status.HTTP_404_NOT_FOUND, "primero registra tu WhatsApp"),
    WhatsAppBusinessUnavailableError: (
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "conectar un número propio no está disponible todavía",
    ),
    WhatsAppSetupMismatchError: (
        status.HTTP_409_CONFLICT,
        "ese número no corresponde a tu conexión, vuelve a intentarlo",
    ),
    KapsoPlatformError: (
        status.HTTP_502_BAD_GATEWAY,
        "WhatsApp no está disponible, intenta de nuevo",
    ),
    GmailNotConnectedError: (status.HTTP_404_NOT_FOUND, "no encontramos la conexión con Gmail"),
    GmailAlreadyConnectedError: (status.HTTP_409_CONFLICT, "Gmail ya está conectado"),
    GmailProviderError: (status.HTTP_502_BAD_GATEWAY, "Gmail no está disponible, intenta de nuevo"),
    WebhookSignatureError: (status.HTTP_401_UNAUTHORIZED, "firma del webhook inválida"),
    UnknownBankError: (status.HTTP_404_NOT_FOUND, "no encontramos el banco"),
    StatementNotFoundError: (status.HTTP_404_NOT_FOUND, "no encontramos el estado de cuenta"),
    StatementNotRetryableError: (
        status.HTTP_409_CONFLICT,
        "el estado de cuenta no está esperando un reintento",
    ),
    WrongPdfPasswordError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "la clave del PDF es incorrecta",
    ),
    StatementParseError: (status.HTTP_422_UNPROCESSABLE_CONTENT, "el archivo no es un PDF legible"),
    StatementTooLargeError: (status.HTTP_413_CONTENT_TOO_LARGE, "el PDF es demasiado grande"),
    UploadFileLimitError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        f"Puedes subir hasta {MAX_UPLOAD_FILES} PDF por vez.",
    ),
    UploadBankLimitError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        f"Puedes subir extractos de hasta {MAX_UPLOAD_BANKS} bancos distintos. "
        "Quita un banco nuevo para seguir.",
    ),
    MemoryGenerationError: (status.HTTP_503_SERVICE_UNAVAILABLE, "falló la memoria financiera"),
    CalendarItemNotFoundError: (
        status.HTTP_404_NOT_FOUND,
        "no encontramos el evento del calendario",
    ),
    CalendarItemStateError: (
        status.HTTP_409_CONFLICT,
        "el evento del calendario no permite eso ahora",
    ),
    PlannedDateOutOfRangeError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "la fecha planificada debe estar entre hoy y la fecha de vencimiento",
    ),
    FormNotOpenError: (status.HTTP_409_CONFLICT, "este formulario no está abierto"),
    OnboardingStepError: (
        status.HTTP_409_CONFLICT,
        "la bienvenida no puede recibir esa respuesta ahora",
    ),
    UnofferedBankError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "elige uno de los bancos que ofrece este formulario",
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
        expose_headers=["X-Pdf-Locked"],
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
