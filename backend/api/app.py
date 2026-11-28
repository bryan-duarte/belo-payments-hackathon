from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial

from fastapi import FastAPI, Request, status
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
from modules.belo_gateway.errors import CardNotFoundError
from modules.demo_access.errors import OpenSignupDisabledError
from modules.guardrails.errors import GuardrailRejectionError
from modules.payments.errors import OperationNotFoundError, OperationStateError
from modules.policy.errors import PolicyVersionConflictError

logger = get_logger(__name__)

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
}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()
    configure_logging(settings.log_format)
    pools = build_pools(settings.db)
    checkpointers = Checkpointers(settings.db)
    await checkpointers.open()
    logger.info("db_pools_ready", databases=["product", "agent"])
    registry = ExecutionRegistry()
    clients: Clients | None = None
    try:
        app.state.settings = settings
        clients = await build_clients(settings, pools, checkpointers, registry)
        await clients.realtime.start()
        await clients.payments.reconcile_unfinished()
        await clients.agent.sweep_orphans()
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
    app.add_exception_handler(GuardrailRejectionError, _reject_unsafe_input)
    for error_type, (status_code, detail) in DOMAIN_ERROR_RESPONSES.items():
        app.add_exception_handler(error_type, partial(_reject_domain_error, status_code, detail))
    app.include_router(api_router)
    return app


def _reject_domain_error(
    status_code: int, detail: str, request: Request, error: Exception
) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"detail": detail})


def _reject_unsafe_input(request: Request, error: GuardrailRejectionError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"violations": [violation.model_dump() for violation in error.verdict.violations]},
    )


app = create_app()
