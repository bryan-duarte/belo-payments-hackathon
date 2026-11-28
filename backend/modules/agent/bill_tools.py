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
from modules.agent.dependencies import AgentRunDependencies
from modules.agent.events import RunEventRecorder
from modules.agent.state import RunState

GET_BILL_TOOL = "get_bill"
CHECK_BILL_TOOL = "check_bill"
PREPARE_ORDER_TOOL = "prepare_belo_order"
TOOL_DESCRIPTIONS = {
    GET_BILL_TOOL: "Step 1. Read the bill of this run: payee, amount, due date. Takes no input.",
    CHECK_BILL_TOOL: (
        "Step 2. Check the bill for a duplicate, an unusual amount and the Belo balance. "
        "Takes no input."
    ),
    PREPARE_ORDER_TOOL: (
        "Step 3. Prepare the Belo payment order from the bill. Code copies the payee, the "
        "amount and the date. You give only `notes`: warnings for the user, or an empty string."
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
                self._checks = [_check("bill", FAIL, "The bill has no payee or no amount.")]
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
                return _json({"error": "check the bill first", "next_tool": CHECK_BILL_TOOL})
            if _has_fail(self._checks):
                return _final({"error": "a check failed", "checks": self._checks})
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
                reason = f"{other.title} has the same payee and amount ({other.status.value})."
                return _check("duplicate", FAIL, reason)
        for row in await self._deps.statements.transactions_since(self._state.owner_id, since):
            if (
                row.direction is TransactionDirection.DEBIT
                and _same_payee(row.description, item.payee)
                and row.amount.currency == item.amount.currency
                and _same_amount(row.amount.amount, item.amount.amount)
            ):
                reason = f"A statement debit on {row.posted_at.isoformat()} has the same amount."
                return _check("duplicate", FAIL, reason)
        return _check(
            "duplicate", PASS, f"No same payment in the last {DUPLICATE_WINDOW_DAYS} days."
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
            return _check("usual_amount", PASS, "No payment history for this payee.")
        usual = Decimal(str(median(medians)))
        if item.amount.amount > usual * UNUSUAL_AMOUNT_FACTOR:
            reason = f"The amount is more than 1.5 times the usual {usual:f}."
            return _check("usual_amount", WARN, reason)
        return _check("usual_amount", PASS, f"The amount is close to the usual {usual:f}.")

    async def _balance_check(self, item: CalendarItem) -> dict[str, str]:
        assert item.amount is not None
        currency = item.amount.currency
        available = [
            balance.available
            for balance in await self._deps.accounts.balances(self._state.owner_id)
            if balance.currency == currency and not is_statement_account(balance.account_id)
        ]
        if not available:
            return _check("balance", WARN, f"You have no Belo account in {currency.value}.")
        best = max(available)
        if best < item.amount.amount:
            reason = f"Your {currency.value} balance is {best:f}, less than the bill."
            return _check("balance", WARN, reason)
        return _check("balance", PASS, f"Your {currency.value} balance covers the bill.")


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


def _money_json(item: CalendarItem) -> dict[str, object] | None:
    return item.amount.model_dump(mode="json") if item.amount else None


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


def _json(payload: dict[str, object]) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _final(payload: dict[str, object]) -> str:
    return _json({**payload, "final": True})
