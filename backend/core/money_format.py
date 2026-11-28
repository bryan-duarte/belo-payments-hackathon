from decimal import Decimal

from contracts.money import Money

DISPLAY_QUANTUM = Decimal("0.01")


def format_amount(amount: Decimal) -> str:
    has_sub_cent_digits = amount != amount.quantize(DISPLAY_QUANTUM)
    if has_sub_cent_digits:
        return f"{amount.normalize():,f}"
    return f"{amount.quantize(DISPLAY_QUANTUM):,f}"


def format_money(money: Money) -> str:
    return f"{format_amount(money.amount)} {money.currency.value}"
