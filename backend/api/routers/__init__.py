from fastapi import APIRouter, Depends

from api.deps import get_current_user
from api.routers.accounts import accounts_router
from api.routers.advisor import advisor_router
from api.routers.agent import agent_router
from api.routers.audit import audit_router
from api.routers.auth import auth_router
from api.routers.belo import belo_callback_router, belo_router
from api.routers.calendar import calendar_router
from api.routers.cards import cards_router
from api.routers.demo import demo_router
from api.routers.financial_profile import financial_profile_router
from api.routers.gmail import gmail_router
from api.routers.inbox import inbox_router
from api.routers.intake_webhooks import intake_webhooks_router
from api.routers.memories import memories_router
from api.routers.onboarding import onboarding_router
from api.routers.operations import operations_router
from api.routers.policy import policy_router
from api.routers.statements import statements_router
from api.routers.webhooks import webhooks_router
from api.routers.whatsapp import whatsapp_router

PROTECTED_ROUTERS = (
    inbox_router,
    agent_router,
    operations_router,
    policy_router,
    accounts_router,
    cards_router,
    advisor_router,
    audit_router,
    memories_router,
    webhooks_router,
    belo_router,
    whatsapp_router,
    gmail_router,
    statements_router,
    financial_profile_router,
    calendar_router,
    onboarding_router,
    demo_router,
)

api_router = APIRouter()


@api_router.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}


api_router.include_router(auth_router)
api_router.include_router(belo_callback_router)
api_router.include_router(intake_webhooks_router)
for protected_router in PROTECTED_ROUTERS:
    api_router.include_router(protected_router, dependencies=[Depends(get_current_user)])
