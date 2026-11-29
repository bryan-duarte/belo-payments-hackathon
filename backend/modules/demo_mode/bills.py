"""The bills a judge can make arrive from the demo panel, by Gmail or by WhatsApp."""

from datetime import date, timedelta
from decimal import Decimal

from modules.demo_mode.pdfs import Bill

BILL_DUE_DAYS = 12


def demo_bills(today: date) -> dict[str, Bill]:
    """Each bill is issued today, so it always lands in the coming weeks of the calendar."""
    due = today + timedelta(days=BILL_DUE_DAYS)
    bills = [
        Bill(
            key="enel",
            company="Enel",
            service="Electricidad",
            client_number="2840193-K",
            amount=Decimal(52_870),
            issued=today,
            due=due,
            filename=f"Boleta_Enel_{today:%Y%m}.pdf",
            sender_email="boletas@enel.cl",
            sender_name="Enel Clientes",
            color="#0f4fa8",
        ),
        Bill(
            key="aguas",
            company="Aguas Andinas",
            service="Agua potable",
            client_number="613902-4",
            amount=Decimal(23_640),
            issued=today,
            due=due + timedelta(days=3),
            filename=f"AguasAndinas_{today:%Y%m}.pdf",
            sender_email="boletaelectronica@aguasandinas.cl",
            sender_name="Aguas Andinas",
            color="#0077c8",
        ),
        Bill(
            key="vtr",
            company="VTR",
            service="Internet hogar 600 Mbps",
            client_number="90817263",
            amount=Decimal(29_990),
            issued=today,
            due=due + timedelta(days=5),
            filename=f"VTR_Boleta_{today:%Y%m}.pdf",
            sender_email="boleta@vtr.cl",
            sender_name="VTR",
            color="#d6001c",
        ),
        Bill(
            key="gastos_comunes",
            company="Edificio Manuel Montt",
            service="Gastos comunes",
            client_number="Depto 803",
            amount=Decimal(94_300),
            issued=today,
            due=today + timedelta(days=8),
            filename=f"GastosComunes_{today:%Y%m}.pdf",
            sender_email="administracion@edificiomontt.cl",
            sender_name="Administración Edificio",
            color="#5b3cc4",
        ),
    ]
    return {bill.key: bill for bill in bills}
