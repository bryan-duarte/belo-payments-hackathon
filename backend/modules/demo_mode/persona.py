"""The demo persona: one invented Chilean customer with six months of statements.

Everything here is fake. Dates follow the calendar of the day the data is built, so a judge
always sees recent statements and upcoming due dates. The same day always yields the same data.
"""

import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

HOLDER_NAME = "CAMILA ANDREA ROJAS MUÑOZ"
HOLDER_FIRST_NAME = "Camila"
HOLDER_RUT = "11.111.111-1"
HOLDER_ADDRESS = "AV. MANUEL MONTT 1245 DEPTO 803, PROVIDENCIA, SANTIAGO"
DEMO_EMAIL = "camila.demo@kalendium.app"
BCI_PDF_PASSWORD = "11111111"
"""Shown to the judge in the statement email, so the password step can be tried."""
STATEMENT_MONTHS = 6
SEED = 20261129


@dataclass(frozen=True)
class Line:
    posted_at: date
    description: str
    place: str
    amount: Decimal
    installment: str = ""
    currency: str = "CLP"


@dataclass(frozen=True)
class Statement:
    product: str
    """bci_card | cmr_card | falabella_account"""
    bank_slug: str
    bank_name: str
    period_start: date
    period_end: date
    due_date: date | None
    lines: tuple[Line, ...]
    total_due: Decimal
    minimum_due: Decimal | None
    card_last4: str | None
    opening_balance: Decimal | None = None


@dataclass(frozen=True)
class Product:
    key: str
    bank_slug: str
    bank_name: str
    close_day: int
    due_after_days: int | None
    card_last4: str | None
    recurring: tuple[tuple[int, str, str, int, float], ...] = field(default_factory=tuple)


BCI_CARD = Product(
    key="bci_card",
    bank_slug="bci",
    bank_name="BCI",
    close_day=26,
    due_after_days=15,
    card_last4="4821",
    recurring=(
        (3, "ENEL DISTRIBUCION CHILE PAC", "SANTIAGO", 48230, 0.18),
        (5, "AGUAS ANDINAS PAC", "SANTIAGO", 21480, 0.15),
        (6, "METROGAS PAC", "SANTIAGO", 32990, 0.30),
        (8, "ENTEL PCS PLAN 5G", "SANTIAGO", 25990, 0.0),
        (9, "VTR BANDA ANCHA 600 MEGAS", "SANTIAGO", 27990, 0.0),
        (12, "NETFLIX.COM", "LOS GATOS", 10990, 0.0),
        (14, "SMARTFIT LAS CONDES", "LAS CONDES", 24990, 0.0),
        (15, "SEGURO AUTOMOTRIZ HDI", "SANTIAGO", 38750, 0.0),
        (18, "ISAPRE COLMENA COMPLEMENTO", "SANTIAGO", 19870, 0.0),
    ),
)
CMR_CARD = Product(
    key="cmr_card",
    bank_slug="falabella",
    bank_name="Banco Falabella",
    close_day=5,
    due_after_days=20,
    card_last4="7310",
    recurring=(
        (2, "DISNEY PLUS", "SANTIAGO", 9990, 0.0),
        (4, "APPLE.COM/BILL ICLOUD", "CUPERTINO", 2900, 0.0),
        (10, "TOTTUS LA REINA", "LA REINA", 54000, 0.35),
        (20, "SEGURO DE VIDA CMR", "SANTIAGO", 7990, 0.0),
    ),
)
FALABELLA_ACCOUNT = Product(
    key="falabella_account",
    bank_slug="falabella",
    bank_name="Banco Falabella",
    close_day=31,
    due_after_days=None,
    card_last4=None,
)
PRODUCTS = (BCI_CARD, CMR_CARD, FALABELLA_ACCOUNT)

BCI_VARIABLE = (
    ("JUMBO KENNEDY", "LAS CONDES", 35000, 98000),
    ("LIDER EXPRESS PROVIDENCIA", "PROVIDENCIA", 9000, 32000),
    ("UNIMARC MANUEL MONTT", "PROVIDENCIA", 7000, 26000),
    ("COPEC AV APOQUINDO", "LAS CONDES", 28000, 52000),
    ("SHELL COSTANERA NORTE", "SANTIAGO", 25000, 48000),
    ("UBER TRIP", "SANTIAGO", 3800, 14500),
    ("RAPPI CHILE", "SANTIAGO", 9900, 28900),
    ("PEDIDOSYA", "SANTIAGO", 8900, 24900),
    ("STARBUCKS COSTANERA CENTER", "PROVIDENCIA", 4200, 8900),
    ("FARMACIAS CRUZ VERDE", "PROVIDENCIA", 5900, 34000),
    ("MERCADOPAGO*MERCADOLIBRE", "SANTIAGO", 12990, 74990),
    ("CINEPLANET COSTANERA", "PROVIDENCIA", 11800, 21600),
)
CMR_VARIABLE = (
    ("FALABELLA COSTANERA", "PROVIDENCIA", 19990, 89990),
    ("SODIMAC HOMECENTER", "LA REINA", 8990, 64990),
    ("IKEA LA FLORIDA", "LA FLORIDA", 14990, 79990),
    ("PARIS.CL", "SANTIAGO", 14990, 59990),
)
BCI_INSTALLMENTS = (("FALABELLA.COM NOTEBOOK LENOVO", 719940, 12, -6),)
CMR_INSTALLMENTS = (("LATAM AIRLINES SCL-PMC", 389700, 6, 1),)
SPOTIFY = "SPOTIFY P3B8C1D2E4"
SPOTIFY_OLD, SPOTIFY_NEW = 6490, 7490
SPOTIFY_HIKE_MONTH = 3
CHATGPT = "OPENAI *CHATGPT SUBSCR"
CHATGPT_USD = Decimal("20.00")
SALARY = "REMUNERACION ANDES TECNOLOGIA SPA"
SALARY_AMOUNT = 1_850_000
RENT = "TRANSF. A INMOBILIARIA LOS ANDES ARRIENDO"
RENT_AMOUNT = 650_000
SUSPICIOUS = "XSOLLA*GAMESTORE LIMASSOL"
SUSPICIOUS_AMOUNT = 189_990


def build_statements(today: date, months: int = STATEMENT_MONTHS) -> list[Statement]:
    """Every demo statement, oldest first, for the last `months` closed periods."""
    statements: list[Statement] = []
    for product in PRODUCTS:
        rng = random.Random(f"{SEED}-{product.key}")
        closings = _closings(today, product.close_day, months)
        previous_total = Decimal(0)
        for index, period_end in enumerate(closings):
            period_start = (
                closings[index - 1] + timedelta(days=1)
                if index
                else _month_shift(period_end, -1) + timedelta(days=1)
            )
            is_last = index == len(closings) - 1
            if product is FALABELLA_ACCOUNT:
                statement = _account_statement(rng, period_start, period_end, index)
            else:
                statement = _card_statement(
                    rng, product, period_start, period_end, index, is_last, previous_total
                )
            previous_total = statement.total_due
            statements.append(statement)
    return sorted(statements, key=lambda statement: statement.period_end)


def _card_statement(
    rng: random.Random,
    product: Product,
    start: date,
    end: date,
    index: int,
    is_last: bool,
    previous_total: Decimal,
) -> Statement:
    span = max((end - start).days, 1)
    lines: list[Line] = []
    for day, description, place, amount, jitter in product.recurring:
        posted = start + timedelta(days=(day + span) % span)
        lines.append(Line(posted, description, place, _jitter(rng, amount, jitter)))
    variable = BCI_VARIABLE if product is BCI_CARD else CMR_VARIABLE
    count = rng.randint(16, 22) if product is BCI_CARD else rng.randint(6, 9)
    for _ in range(count):
        description, place, low, high = rng.choice(variable)
        posted = start + timedelta(days=rng.randint(0, span))
        lines.append(Line(posted, description, place, _round(rng.uniform(low, high))))
    installments = BCI_INSTALLMENTS if product is BCI_CARD else CMR_INSTALLMENTS
    for description, total, count_total, first_index in installments:
        number = index - first_index + 1
        if 1 <= number <= count_total:
            lines.append(
                Line(
                    start + timedelta(days=2),
                    description,
                    "SANTIAGO",
                    _round(total / count_total),
                    f"{number:02d}/{count_total:02d}",
                )
            )
    if product is BCI_CARD:
        spotify = SPOTIFY_NEW if index >= SPOTIFY_HIKE_MONTH else SPOTIFY_OLD
        lines.append(Line(start + timedelta(days=11), SPOTIFY, "STOCKHOLM", Decimal(spotify)))
        lines.append(
            Line(start + timedelta(days=16), CHATGPT, "SAN FRANCISCO", CHATGPT_USD, currency="USD")
        )
        if is_last:
            netflix = next(line for line in lines if line.description == "NETFLIX.COM")
            lines.append(
                Line(
                    netflix.posted_at + timedelta(days=1),
                    "NETFLIX.COM",
                    "LOS GATOS",
                    netflix.amount,
                )
            )
            lines.append(
                Line(end - timedelta(days=2), SUSPICIOUS, "LIMASSOL", Decimal(SUSPICIOUS_AMOUNT))
            )
    lines.sort(key=lambda line: (line.posted_at, line.description))
    if previous_total:
        lines.insert(
            0,
            Line(start + timedelta(days=12), "PAGO TARJETA - GRACIAS", "", -previous_total),
        )
    total = sum(
        (line.amount for line in lines if line.amount > 0 and line.currency == "CLP"), Decimal(0)
    )
    minimum = max(_round(float(total) * 0.05), Decimal(25000))
    due = end + timedelta(days=product.due_after_days or 0)
    return Statement(
        product=product.key,
        bank_slug=product.bank_slug,
        bank_name=product.bank_name,
        period_start=start,
        period_end=end,
        due_date=due,
        lines=tuple(lines),
        total_due=total,
        minimum_due=minimum,
        card_last4=product.card_last4,
    )


def _account_statement(rng: random.Random, start: date, end: date, index: int) -> Statement:
    """A checking-account cartola: salary in; rent, card payments and cash out."""
    lines = [
        Line(_business_day(start + timedelta(days=4)), RENT, "", Decimal(-RENT_AMOUNT)),
        Line(
            start + timedelta(days=9),
            "PAGO TARJETA BCI 4821",
            "",
            Decimal(-rng.randint(70, 95) * 10_000),
        ),
        Line(
            start + timedelta(days=24),
            "PAGO TARJETA CMR 7310",
            "",
            Decimal(-rng.randint(12, 30) * 10_000),
        ),
        Line(
            start + timedelta(days=13),
            "GIRO CAJERO AUTOMATICO",
            "",
            Decimal(-rng.choice((40, 60, 80)) * 1_000),
        ),
        Line(start + timedelta(days=19), "TRANSF. A AHORRO META VIAJE", "", Decimal(-150_000)),
        Line(_business_day(end - timedelta(days=1)), SALARY, "", Decimal(SALARY_AMOUNT)),
        Line(
            start + timedelta(days=7),
            "TRANSF. DE FRANCISCA ROJAS",
            "",
            Decimal(rng.choice((15, 25, 32)) * 1_000),
        ),
    ]
    if index % 2 == 0:
        lines.append(
            Line(start + timedelta(days=15), "PAC GASTOS COMUNES EDIFICIO", "", Decimal(-87_400))
        )
    else:
        lines.append(
            Line(start + timedelta(days=15), "PAC GASTOS COMUNES EDIFICIO", "", Decimal(-91_200))
        )
    lines.sort(key=lambda line: line.posted_at)
    opening = Decimal(420_000 + index * 35_000)
    closing = opening + sum((line.amount for line in lines), Decimal(0))
    return Statement(
        product=FALABELLA_ACCOUNT.key,
        bank_slug=FALABELLA_ACCOUNT.bank_slug,
        bank_name=FALABELLA_ACCOUNT.bank_name,
        period_start=start,
        period_end=end,
        due_date=None,
        lines=tuple(lines),
        total_due=closing,
        minimum_due=None,
        card_last4=None,
        opening_balance=opening,
    )


def _closings(today: date, close_day: int, months: int) -> list[date]:
    """The last `months` closing dates on or before today."""
    closings = []
    cursor = _clamped(today.year, today.month, close_day)
    if cursor > today:
        cursor = _month_shift(cursor, -1, close_day)
    for _ in range(months):
        closings.append(cursor)
        cursor = _month_shift(cursor, -1, close_day)
    return list(reversed(closings))


def _month_shift(day: date, delta: int, wanted_day: int | None = None) -> date:
    index = day.year * 12 + day.month - 1 + delta
    year, month = divmod(index, 12)
    return _clamped(year, month + 1, wanted_day or day.day)


def _clamped(year: int, month: int, day: int) -> date:
    next_month = date(year + (month == 12), month % 12 + 1, 1)
    return min(date(year, month, 1) + timedelta(days=day - 1), next_month - timedelta(days=1))


def _business_day(day: date) -> date:
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def _jitter(rng: random.Random, amount: int, jitter: float) -> Decimal:
    return _round(amount * (1 + rng.uniform(-jitter, jitter)))


def _round(value: float) -> Decimal:
    return Decimal(round(value / 10) * 10)
