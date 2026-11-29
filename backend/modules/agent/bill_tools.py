import asyncio
import json
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from statistics import median

from langchain_core.tools import BaseTool, StructuredTool

from contracts.accounts import is_statement_account
from contracts.belo import TransactionDirection
from contracts.calendar import BeloOrder, CalendarItem, CalendarItemStatus
from contracts.money import Money
from core.money_format import format_money
from modules.agent.dependencies import AgentRunDependencies
from modules.agent.events import RunEventRecorder
from modules.agent.state import RunState

GET_BILL_TOOL = "get_bill"
CHECK_BILL_TOOL = "check_bill"
PREPARE_ORDER_TOOL = "prepare_belo_order"
TOOL_DESCRIPTIONS = {
    GET_BILL_TOOL: (
        "Paso 1. Lee la cuenta de esta ejecución: destinatario, monto y fecha de "
        "vencimiento. No recibe parámetros."
    ),
    CHECK_BILL_TOOL: (
        "Paso 2. Revisa si la cuenta está duplicada, si el monto es inusual y si alcanza el "
        "saldo en Belo. No recibe parámetros."
    ),
    PREPARE_ORDER_TOOL: (
        "Paso 3. Prepara la orden de pago Belo a partir de la cuenta. El código copia el "
        "destinatario, el monto y la fecha. Tú solo entregas `notes`: advertencias para el "
        "usuario en español de Chile, o un string vacío."
    ),
}
DUPLICATE_WINDOW_DAYS = 45
SAME_AMOUNT_TOLERANCE = Decimal("0.005")
UNUSUAL_AMOUNT_FACTOR = Decimal("1.5")
SETTLED_STATUSES = (CalendarItemStatus.PAID, CalendarItemStatus.AWAITING_PAYMENT)
NON_WORD = re.compile(r"[^a-z0-9]+")
PASS, WARN, FAIL = "pass", "warn", "fail"


class BillOrderTools:
    """Tools with no free input, called in a strict order. Code decides whether money moves."""

    def __init__(
        self, state: RunState, deps: AgentRunDependencies, events: RunEventRecorder
    ) -> None:
        self._state = state
        self._deps = deps
        self._events = events
        self._step_lock = asyncio.Lock()
        self._checks: list[dict[str, str]] | None = None
        self._order: BeloOrder | None = None

    def as_tools(self) -> list[BaseTool]:
        coroutines = {
            GET_BILL_TOOL: self.get_bill,
            CHECK_BILL_TOOL: self.check_bill,
            PREPARE_ORDER_TOOL: self.prepare_belo_order,
        }
        return [
            StructuredTool.from_function(
                coroutine=coroutine, name=name, description=TOOL_DESCRIPTIONS[name]
            )
            for name, coroutine in coroutines.items()
        ]

    async def get_bill(self) -> str:
        item = await self._item()
        return _json(
            {
                "title": item.title,
                "payee": item.payee,
                "amount": _money_json(item),
                "due_date": _iso(item.due_date),
                "planned_date": _iso(item.planned_date),
                "reference": item.details.get("reference"),
                "next_tool": CHECK_BILL_TOOL,
            }
        )

    async def check_bill(self) -> str:
        async with self._step_lock:
            item = await self._item()
            if item.payee is None or item.amount is None:
                self._checks = [
                    _check("bill", FAIL, "La cuenta no tiene destinatario o no tiene monto.")
                ]
            else:
                self._checks = [
                    await self._duplicate_check(item),
                    await self._usual_amount_check(item),
                    await self._balance_check(item),
                ]
            if _has_fail(self._checks):
                return _final({"checks": self._checks})
            return _json({"checks": self._checks, "next_tool": PREPARE_ORDER_TOOL})

    async def prepare_belo_order(self, notes: str) -> str:
        async with self._step_lock:
            if self._order is not None:
                return _final({"error": "order_already_prepared"})
            if self._checks is None:
                return _json({"error": "primero revisa la cuenta", "next_tool": CHECK_BILL_TOOL})
            if _has_fail(self._checks):
                return _final({"error": "una revisión falló", "checks": self._checks})
            item = await self._item()
            order = self._order_for(item, notes)
            await self._deps.calendar.store_order(self._state.owner_id, item.id, order)
            self._order = order
            await self._events.belo_order_prepared(item.id, order, self._checks)
        return _final({"order": order.model_dump(mode="json"), "checks": self._checks})

    def _order_for(self, item: CalendarItem, notes: str) -> BeloOrder:
        assert item.payee is not None and item.amount is not None
        reference = item.details.get("reference")
        return BeloOrder(
            payee=item.payee,
            amount=item.amount,
            reference=str(reference) if reference else None,
            pay_by=item.due_date or date.today(),
            console_url=self._deps.belo_console_url,
            notes=[notes.strip()] if notes.strip() else [],
            prepared_by_run=self._state.run_id,
            prepared_at=datetime.now(UTC),
        )

    async def _item(self) -> CalendarItem:
        if self._state.calendar_item_id is None:
            raise ValueError("a bill-order run needs a calendar item")
        return await self._deps.calendar.item(self._state.owner_id, self._state.calendar_item_id)

    async def _duplicate_check(self, item: CalendarItem) -> dict[str, str]:
        assert item.payee is not None and item.amount is not None
        since = date.today() - timedelta(days=DUPLICATE_WINDOW_DAYS)
        for other in await self._deps.calendar.items(self._state.owner_id):
            if (
                other.id != item.id
                and other.status in SETTLED_STATUSES
                and _same_payee(other.payee, item.payee)
                and other.amount is not None
                and other.amount.currency == item.amount.currency
                and _same_amount(other.amount.amount, item.amount.amount)
                and (other.due_date or other.updated_at.date()) >= since
            ):
                reason = (
                    f"{other.title} tiene el mismo destinatario y monto ({other.status.value})."
                )
                return _check("duplicate", FAIL, reason)
        for row in await self._deps.statements.transactions_since(self._state.owner_id, since):
            if (
                row.direction is TransactionDirection.DEBIT
                and _same_payee(row.description, item.payee)
                and row.amount.currency == item.amount.currency
                and _same_amount(row.amount.amount, item.amount.amount)
            ):
                posted_on = f"{row.posted_at:%d-%m-%Y}"
                reason = f"Un cargo del estado de cuenta del {posted_on} tiene el mismo monto."
                return _check("duplicate", FAIL, reason)
        return _check(
            "duplicate", PASS, f"No hay un pago igual en los últimos {DUPLICATE_WINDOW_DAYS} días."
        )

    async def _usual_amount_check(self, item: CalendarItem) -> dict[str, str]:
        assert item.payee is not None and item.amount is not None
        medians = [
            Decimal(str(fact.structured["amount_median"]))
            for fact in await self._deps.financial_memory.facts(self._state.owner_id)
            if _same_payee(fact.subject_display, item.payee)
            and fact.structured.get("amount_median") is not None
            and fact.structured.get("currency") == item.amount.currency.value
        ]
        if not medians:
            return _check("usual_amount", PASS, "No hay pagos anteriores a este destinatario.")
        usual = Decimal(str(median(medians)))
        if item.amount.amount > usual * UNUSUAL_AMOUNT_FACTOR:
            reason = f"El monto es más de 1,5 veces lo habitual ({_amount_text(usual, item)})."
            return _check("usual_amount", WARN, reason)
        return _check(
            "usual_amount",
            PASS,
            f"El monto es parecido a lo habitual ({_amount_text(usual, item)}).",
        )

    async def _balance_check(self, item: CalendarItem) -> dict[str, str]:
        assert item.amount is not None
        currency = item.amount.currency
        available = [
            balance.available
            for balance in await self._deps.accounts.balances(self._state.owner_id)
            if balance.currency == currency and not is_statement_account(balance.account_id)
        ]
        if not available:
            return _check("balance", WARN, f"No tienes una cuenta Belo en {currency.value}.")
        best = max(available)
        if best < item.amount.amount:
            reason = (
                f"Tu saldo en {currency.value} es {_amount_text(best, item)}, menos que la cuenta."
            )
            return _check("balance", WARN, reason)
        return _check("balance", PASS, f"Tu saldo en {currency.value} alcanza para la cuenta.")


def _same_payee(candidate: str | None, payee: str) -> bool:
    if not candidate:
        return False
    left, right = _words(candidate), _words(payee)
    return bool(left and right) and (left in right or right in left)


def _words(text: str) -> str:
    return NON_WORD.sub(" ", text.lower()).strip()


def _same_amount(other: Decimal, amount: Decimal) -> bool:
    return abs(other - amount) <= amount * SAME_AMOUNT_TOLERANCE


def _has_fail(checks: list[dict[str, str]]) -> bool:
    return any(check["result"] == FAIL for check in checks)


def _check(check_id: str, result: str, reason: str) -> dict[str, str]:
    return {"id": check_id, "result": result, "reason": reason}


def _amount_text(amount: Decimal, item: CalendarItem) -> str:
    assert item.amount is not None
    return format_money(Money(amount=amount, currency=item.amount.currency))


def _money_json(item: CalendarItem) -> dict[str, object] | None:
    return item.amount.model_dump(mode="json") if item.amount else None


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


def _json(payload: dict[str, object]) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _final(payload: dict[str, object]) -> str:
    return _json({**payload, "final": True})
