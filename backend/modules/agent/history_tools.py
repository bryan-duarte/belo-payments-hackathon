import json
from datetime import date
from decimal import Decimal, InvalidOperation

from langchain_core.tools import BaseTool, StructuredTool

from contracts.belo import TransactionDirection
from contracts.money import Currency
from contracts.statements import TransactionQuery, TransactionSource
from core.logging_config import get_logger
from modules.agent.dependencies import AgentRunDependencies
from modules.agent.state import RunState

logger = get_logger(__name__)

LIST_STATEMENTS_TOOL = "list_statements"
SEARCH_HISTORY_TOOL = "search_transaction_history"
HISTORY_TOOL_NAMES = frozenset({LIST_STATEMENTS_TOOL, SEARCH_HISTORY_TOOL})
LIST_STATEMENTS_DESCRIPTION = (
    "Lista los estados de cuenta (cartolas) que el usuario entregó: banco, tarjeta, período, "
    "fecha de pago, monto total, cantidad de movimientos, de dónde vino (gmail, upload, "
    "whatsapp) y su estado. Solo lectura."
)
SEARCH_HISTORY_DESCRIPTION = (
    "Busca en el historial completo de movimientos del usuario, de todas las fuentes: "
    "cartolas de bancos (source 'statement') y cuentas Belo (source 'belo'). Cada movimiento "
    "trae su fuente. Todos los filtros son opcionales: since y until (YYYY-MM-DD), text (parte "
    "de la descripción, como 'uber'), source, direction ('debit' cargo o 'credit' abono), "
    "bank_slug, currency, min_amount y max_amount (strings decimales con punto) y limit "
    "(1-100 filas). Devuelve las filas más nuevas y totales calculados sobre TODAS las "
    "coincidencias: cantidad, primera y última fecha, suma por moneda y dirección, los "
    "comercios con más gasto y la cantidad por fuente. Usa esos totales; no sumes a mano. "
    "Solo lectura."
)
DEFAULT_ROWS = 30
MAX_ROWS = 100


class HistoryTools:
    """Read-only access to the user's stored statements and transaction ledger."""

    def __init__(self, state: RunState, deps: AgentRunDependencies) -> None:
        self._state = state
        self._deps = deps

    async def list_statements(self) -> str:
        views = await self._deps.statements.list_statements(self._state.owner_id)
        return _json([view.model_dump(mode="json") for view in views])

    async def search_transaction_history(
        self,
        since: str | None = None,
        until: str | None = None,
        text: str | None = None,
        source: TransactionSource | None = None,
        direction: TransactionDirection | None = None,
        bank_slug: str | None = None,
        currency: Currency | None = None,
        min_amount: str | None = None,
        max_amount: str | None = None,
        limit: int = DEFAULT_ROWS,
    ) -> str:
        try:
            query = TransactionQuery(
                since=_date(since),
                until=_date(until),
                text=(text or "").strip() or None,
                source=source,
                direction=direction,
                bank_slug=bank_slug or None,
                currency=currency,
                min_amount=_decimal(min_amount),
                max_amount=_decimal(max_amount),
                limit=min(max(limit, 1), MAX_ROWS),
            )
        except (ValueError, InvalidOperation) as invalid_input:
            return _json({"error": "invalid_filter", "detail": str(invalid_input)})
        await self._deps.accounts.sync_belo_history(self._state.owner_id)
        found = await self._deps.statements.search_transactions(self._state.owner_id, query)
        logger.info(
            "history_searched",
            run_id=str(self._state.run_id),
            matched=found.matched_count,
        )
        return _json(found.model_dump(mode="json"))

    def as_tools(self) -> list[BaseTool]:
        return [
            StructuredTool.from_function(
                coroutine=self.list_statements,
                name=LIST_STATEMENTS_TOOL,
                description=LIST_STATEMENTS_DESCRIPTION,
            ),
            StructuredTool.from_function(
                coroutine=self.search_transaction_history,
                name=SEARCH_HISTORY_TOOL,
                description=SEARCH_HISTORY_DESCRIPTION,
            ),
        ]


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value.strip()) if value and value.strip() else None


def _decimal(value: str | None) -> Decimal | None:
    return Decimal(value.strip()) if value and value.strip() else None


def _json(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False)
