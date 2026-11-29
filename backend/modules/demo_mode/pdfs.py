"""Renders the demo persona's statements and bills as real PDFs, the way banks send them."""

import io
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from modules.demo_mode.persona import (
    BCI_PDF_PASSWORD,
    HOLDER_ADDRESS,
    HOLDER_NAME,
    HOLDER_RUT,
    Statement,
)

_STYLES = getSampleStyleSheet()
BRAND_COLORS = {"bci_card": "#003a70", "cmr_card": "#2e7d32", "falabella_account": "#1b5e20"}
TITLES = {
    "bci_card": ("Bci", "ESTADO DE CUENTA NACIONAL DE TARJETA DE CRÉDITO", "VISA SIGNATURE"),
    "cmr_card": ("CMR Falabella", "ESTADO DE CUENTA TARJETA CMR MASTERCARD", "CMR MASTERCARD"),
    "falabella_account": ("Banco Falabella", "CARTOLA CUENTA CORRIENTE", ""),
}
CREDIT_LIMITS = {"bci_card": Decimal(3_200_000), "cmr_card": Decimal(1_500_000)}
ACCOUNT_NUMBER = "1-234-567890-1"


def clp(value: Decimal) -> str:
    sign = "-" if value < 0 else ""
    return sign + "$" + f"{abs(value):,.0f}".replace(",", ".")


def usd(value: Decimal) -> str:
    return f"US${value:,.2f}"


def statement_filename(statement: Statement) -> str:
    match statement.product:
        case "bci_card":
            return "EECCvirtual.pdf"
        case "cmr_card":
            return f"Estado de Cuenta CMR_{statement.period_end:%m%Y}.pdf"
        case _:
            return f"Cartola_{statement.period_end:%Y%m}.pdf"


def statement_pdf(statement: Statement) -> bytes:
    """The PDF a bank would attach. BCI's is locked with the demo password, like the real one."""
    if statement.product == "falabella_account":
        content = _account_pdf(statement)
    else:
        content = _card_pdf(statement)
    if statement.product == "bci_card":
        return encrypt(content, BCI_PDF_PASSWORD)
    return content


def encrypt(content: bytes, password: str) -> bytes:
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(content)))
    writer.encrypt(user_password=password, owner_password=None, algorithm="AES-128")
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _styles(color: str) -> tuple[ParagraphStyle, ParagraphStyle, ParagraphStyle, ParagraphStyle]:
    heading = ParagraphStyle(
        "h",
        parent=_STYLES["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=14,
        textColor=colors.HexColor(color),
    )
    logo = ParagraphStyle("logo", parent=heading, fontSize=24)
    normal = ParagraphStyle(
        "n", parent=_STYLES["Normal"], fontName="Helvetica", fontSize=8.5, leading=11
    )
    bold = ParagraphStyle("b", parent=normal, fontName="Helvetica-Bold")
    return logo, heading, normal, bold


def _header_table(rows: list[list[str]]) -> Table:
    return Table(
        rows,
        colWidths=[55 * mm, 120 * mm],
        style=TableStyle(
            [
                ("FONT", (0, 0), (-1, -1), "Helvetica", 8.5),
                ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 8.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        ),
    )


def _movements_table(data: list[list[str]], color: str, widths: list[float]) -> Table:
    table = Table(data, colWidths=[width * mm for width in widths], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 7.5),
                ("FONT", (0, 1), (-1, -1), "Helvetica", 7.5),
                ("FONT", (0, -1), (-1, -1), "Helvetica-Bold", 7.5),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(color)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#f4f6f9")]),
                ("ALIGN", (3, 0), (-1, -1), "RIGHT"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    return table


def _card_pdf(statement: Statement) -> bytes:
    color = BRAND_COLORS[statement.product]
    logo_text, title, card_kind = TITLES[statement.product]
    logo, heading, normal, bold = _styles(color)
    limit = CREDIT_LIMITS[statement.product]
    used = statement.total_due
    story = [
        Paragraph(logo_text, logo),
        Paragraph(title, heading),
        Spacer(1, 4),
        _header_table(
            [
                ["Nombre del titular", HOLDER_NAME],
                ["RUT", HOLDER_RUT],
                ["Número de tarjeta", f"{card_kind} XXXX XXXX XXXX {statement.card_last4}"],
                ["Dirección", HOLDER_ADDRESS],
                ["Fecha estado de cuenta", _d(statement.period_end)],
                [
                    "Período facturado",
                    f"{_d(statement.period_start)} al {_d(statement.period_end)}",
                ],
                ["Pagar hasta", _d(statement.due_date) if statement.due_date else ""],
            ]
        ),
        Spacer(1, 6),
        Table(
            [
                [
                    "Cupo total",
                    "Cupo utilizado",
                    "Cupo disponible",
                    "Monto total facturado a pagar",
                    "Monto mínimo a pagar",
                ],
                [
                    clp(limit),
                    clp(used),
                    clp(limit - used),
                    clp(statement.total_due),
                    clp(statement.minimum_due or Decimal(0)),
                ],
            ],
            colWidths=[33 * mm] * 3 + [45 * mm, 33 * mm],
            style=TableStyle(
                [
                    ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 7.5),
                    ("FONT", (0, 1), (-1, 1), "Helvetica", 9),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef5")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9fb3c8")),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ]
            ),
        ),
        Spacer(1, 6),
        Paragraph(
            "Tasa de interés vigente: rotativo 2,89% mensual · CAE 41,2% · "
            "Moneda: pesos chilenos (CLP). Las compras internacionales se facturan en dólares.",
            normal,
        ),
        Spacer(1, 8),
        Paragraph("DETALLE DE MOVIMIENTOS DEL PERÍODO", bold),
        Spacer(1, 3),
    ]
    data = [
        ["Fecha", "Descripción", "Lugar de operación", "Monto operación", "Cuota", "Valor cuota"]
    ]
    for line in statement.lines:
        amount = usd(line.amount) if line.currency == "USD" else clp(line.amount)
        data.append(
            [
                _d(line.posted_at),
                line.description,
                line.place,
                amount,
                line.installment or "01/01",
                amount,
            ]
        )
    data.append(["", "TOTAL OPERACIONES DEL PERÍODO", "", "", "", clp(statement.total_due)])
    story += [
        _movements_table(data, color, [20, 62, 32, 25, 14, 25]),
        Spacer(1, 8),
        Paragraph(
            "Infórmese sobre la garantía estatal de los depósitos en su banco o en "
            "www.cmfchile.cl. Documento de demostración generado por Kalendium: no es un "
            "estado de cuenta real.",
            normal,
        ),
    ]
    return _build(story, title)


def _account_pdf(statement: Statement) -> bytes:
    color = BRAND_COLORS[statement.product]
    logo_text, title, _ = TITLES[statement.product]
    logo, heading, normal, bold = _styles(color)
    opening = statement.opening_balance or Decimal(0)
    story = [
        Paragraph(logo_text, logo),
        Paragraph(title, heading),
        Spacer(1, 4),
        _header_table(
            [
                ["Titular", HOLDER_NAME],
                ["RUT", HOLDER_RUT],
                ["Cuenta corriente N°", ACCOUNT_NUMBER],
                ["Período", f"{_d(statement.period_start)} al {_d(statement.period_end)}"],
                ["Saldo inicial", clp(opening)],
                ["Saldo final", clp(statement.total_due)],
            ]
        ),
        Spacer(1, 8),
        Paragraph("MOVIMIENTOS", bold),
        Spacer(1, 3),
    ]
    data = [["Fecha", "Descripción", "N° documento", "Cargos", "Abonos", "Saldo"]]
    balance = opening
    for number, line in enumerate(statement.lines, start=1):
        balance += line.amount
        charge = clp(-line.amount) if line.amount < 0 else ""
        deposit = clp(line.amount) if line.amount > 0 else ""
        data.append(
            [_d(line.posted_at), line.description, f"{number:06d}", charge, deposit, clp(balance)]
        )
    data.append(["", "SALDO FINAL", "", "", "", clp(statement.total_due)])
    story += [
        _movements_table(data, color, [20, 70, 22, 24, 24, 24]),
        Spacer(1, 8),
        Paragraph(
            "Documento de demostración generado por Kalendium: no es una cartola real.", normal
        ),
    ]
    return _build(story, title)


@dataclass(frozen=True)
class Bill:
    key: str
    company: str
    service: str
    client_number: str
    amount: Decimal
    issued: date
    due: date
    filename: str
    sender_email: str
    sender_name: str
    color: str


def bill_pdf(bill: Bill) -> bytes:
    logo, heading, normal, bold = _styles(bill.color)
    story = [
        Paragraph(bill.company, logo),
        Paragraph(f"BOLETA ELECTRÓNICA · {bill.service.upper()}", heading),
        Spacer(1, 4),
        _header_table(
            [
                ["Cliente", HOLDER_NAME],
                ["RUT", HOLDER_RUT],
                ["N° de cliente", bill.client_number],
                ["Dirección de suministro", HOLDER_ADDRESS],
                ["Fecha de emisión", _d(bill.issued)],
                ["Fecha de vencimiento", _d(bill.due)],
                ["TOTAL A PAGAR", clp(bill.amount)],
            ]
        ),
        Spacer(1, 8),
        Paragraph(
            "Paga en línea, en el banco o con PAC. Documento de demostración generado por "
            "Kalendium: no es una boleta real.",
            normal,
        ),
    ]
    return _build(story, f"Boleta {bill.company}")


def _build(story: list, title: str) -> bytes:
    out = io.BytesIO()
    SimpleDocTemplate(
        out,
        pagesize=letter,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title=title,
    ).build(story)
    return out.getvalue()


def _d(day: date) -> str:
    return day.strftime("%d/%m/%Y")
