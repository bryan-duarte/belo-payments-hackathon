from decimal import Decimal

from contracts.money import Currency, Money

DISPLAY_QUANTUM = Decimal("0.01")
WHOLE_UNIT = Decimal(1)
WHOLE_UNIT_CURRENCIES = frozenset({Currency.CLP})
ENGLISH_TO_CHILEAN_SEPARATORS = str.maketrans({",": ".", ".": ","})


def format_amount(amount: Decimal, currency: Currency) -> str:
    """Chilean style: "." groups thousands and "," marks decimals. Whole pesos show no decimals."""
    is_whole_unit = currency in WHOLE_UNIT_CURRENCIES and amount == amount.quantize(WHOLE_UNIT)
    has_sub_cent_digits = amount != amount.quantize(DISPLAY_QUANTUM)
    if is_whole_unit:
        english_style = f"{amount.quantize(WHOLE_UNIT):,f}"
    elif has_sub_cent_digits:
        english_style = f"{amount.normalize():,f}"
    else:
        english_style = f"{amount.quantize(DISPLAY_QUANTUM):,f}"
    return english_style.translate(ENGLISH_TO_CHILEAN_SEPARATORS)


def format_money(money: Money) -> str:
    return f"{format_amount(money.amount, money.currency)} {money.currency.value}"
