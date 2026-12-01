import json
from decimal import Decimal, InvalidOperation

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import ValidationError

from contracts.money import Currency, Money
from contracts.payments import PaymentRequest
from modules.agent.dependencies import AgentRunDependencies
from modules.agent.events import RunEventRecorder
from modules.agent.state import RunState

TOOL_DESCRIPTIONS = {
    "list_accounts": "Lista las cuentas Belo del usuario con su moneda y su saldo disponible.",
    "list_transactions": "Lista los movimientos Belo del usuario de los últimos `days` días "
    "(1-90), del más nuevo al más antiguo.",
    "get_rules": "Muestra las reglas del agente que fijó el usuario: operaciones permitidas, "
    "límites por moneda, destinatarios bloqueados, límites por destinatario, el umbral de riesgo "
    "y la confianza mínima.",
    "request_payment": "Crea UNA solicitud de transferencia desde una de las cuentas del usuario. "
    "El motor de reglas la revisa y nunca se ejecuta sola: Belo transfiere solo cuando el usuario "
    "la aprueba. Tú nunca mueves dinero. `amount` es un string decimal con punto, como "
    "'40.00', y `currency` debe coincidir con la moneda de la cuenta. `confidence` es qué tan "
    "seguro estás, de 0 a 1, de que este pago exacto (destinatario, monto, cuenta) es lo que "
    "pidió el usuario; bajo el mínimo del usuario, una persona debe aprobarlo. Escribe `reason` "
    "en español de Chile.",
}
BELO_TOOL_NAMES = frozenset(TOOL_DESCRIPTIONS)
MIN_HISTORY_DAYS = 1
MAX_HISTORY_DAYS = 90


class BeloAgentTools:
    def __init__(
        self, state: RunState, deps: AgentRunDependencies, events: RunEventRecorder
    ) -> None:
        self._state = state
        self._deps = deps
        self._events = events

    async def list_accounts(self) -> str:
        balances = await self._deps.accounts.balances(self._state.owner_id)
        return _json([balance.model_dump(mode="json") for balance in balances])

    async def list_transactions(self, days: int) -> str:
        history_days = min(max(days, MIN_HISTORY_DAYS), MAX_HISTORY_DAYS)
        transactions = await self._deps.accounts.transactions(self._state.owner_id, history_days)
        return _json([transaction.model_dump(mode="json") for transaction in transactions])

    async def get_rules(self) -> str:
        policy = await self._deps.policy.active(self._state.owner_id)
        return _json(policy.model_dump(mode="json", exclude={"id", "created_at"}))

    async def request_payment(
        self,
        account_id: str,
        counterparty: str,
        amount: str,
        currency: Currency,
        reason: str,
        confidence: float,
    ) -> str:
        async with self._state.payment_lock:
            if self._state.operation is not None:
                return _final({"error": "payment_already_requested"})
            try:
                request = self._payment_request(
                    account_id, counterparty, amount, currency, reason, confidence
                )
            except (InvalidOperation, ValidationError) as invalid_input:
                return _json({"error": "invalid_payment", "detail": str(invalid_input)})
            operation = await self._deps.payments.request_payment(request)
            self._state.operation = operation
            await self._events.operation(operation)
        latest_decision = operation.decisions[-1]
        return _final(
            {
                "operation_id": str(operation.id),
                "status": operation.status.value,
                "verdict": latest_decision.verdict.value,
                "explanation": latest_decision.explanation,
            }
        )

    def as_tools(self) -> list[BaseTool]:
        return [
            StructuredTool.from_function(
                coroutine=getattr(self, tool_name), name=tool_name, description=description
            )
            for tool_name, description in TOOL_DESCRIPTIONS.items()
        ]

    def _payment_request(
        self,
        account_id: str,
        counterparty: str,
        amount: str,
        currency: Currency,
        reason: str,
        confidence: float,
    ) -> PaymentRequest:
        return PaymentRequest(
            owner_id=self._state.owner_id,
            run_id=self._state.run_id,
            account_id=account_id,
            counterparty=counterparty,
            amount=Money(amount=Decimal(amount), currency=currency),
            reason=reason,
            agent_confidence=Decimal(str(confidence)),
        )


def _json(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _final(payload: dict[str, object]) -> str:
    return _json({**payload, "final": True})
