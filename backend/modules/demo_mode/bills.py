"""The bills a judge can make arrive, by Gmail or by WhatsApp.

Belo pays only bills that are paid by bank transfer, so every demo bill comes from a
professional or a provider, never from a subscription, a card or a basic household service.
The amounts sit on each side of the default rules, so each bill shows one rule result.
"""

from datetime import date, timedelta
from decimal import Decimal

from contracts.demo import DemoBillResult
from contracts.money import Currency
from contracts.policy import DEFAULT_POLICY
from modules.demo_mode.pdfs import Bill

WELCOME_BILLS = ("ingles", "psicologa", "contadora", "diseno", "abogados")
"""The bills that arrive when a demo account ends onboarding, the ones within the rules first."""


def expected_result(amount: Decimal) -> DemoBillResult:
    limits = DEFAULT_POLICY.limits[Currency.CLP]
    if amount > limits.per_operation_max:
        return DemoBillResult.BLOCKED
    if amount > limits.auto_approve_max:
        return DemoBillResult.OVER_LIMIT
    return DemoBillResult.WITHIN_RULES


def demo_bills(today: date) -> dict[str, Bill]:
    """Each bill is issued today, so it always lands in the coming weeks of the calendar."""
    bills = [
        Bill(
            key="ingles",
            company="Lucía Morales",
            service="Clases de inglés, 4 sesiones",
            client_number="Alumna 118",
            amount=Decimal(38_000),
            issued=today,
            due=today + timedelta(days=5),
            filename=f"Boleta_Honorarios_LMorales_{today:%Y%m}.pdf",
            sender_email="lucia.morales.ingles@gmail.com",
            sender_name="Lucía Morales",
            color="#1d6f5f",
        ),
        Bill(
            key="psicologa",
            company="Centro Psicológico Alma",
            service="Sesión de psicoterapia",
            client_number="Ficha 2291",
            amount=Decimal(45_000),
            issued=today,
            due=today + timedelta(days=7),
            filename=f"CentroAlma_Boleta_{today:%Y%m}.pdf",
            sender_email="pagos@centroalma.cl",
            sender_name="Centro Psicológico Alma",
            color="#7a4b9c",
        ),
        Bill(
            key="contadora",
            company="Herrera Contadores SpA",
            service="Contabilidad mensual y declaración F29",
            client_number="Cliente 0457",
            amount=Decimal(120_000),
            issued=today,
            due=today + timedelta(days=10),
            filename=f"Herrera_Contadores_{today:%Y%m}.pdf",
            sender_email="facturacion@herreracontadores.cl",
            sender_name="Herrera Contadores",
            color="#0f4fa8",
        ),
        Bill(
            key="diseno",
            company="Estudio Tilde",
            service="Diseño de marca para tu emprendimiento",
            client_number="Proyecto 31",
            amount=Decimal(280_000),
            issued=today,
            due=today + timedelta(days=12),
            filename=f"EstudioTilde_Factura_{today:%Y%m}.pdf",
            sender_email="hola@estudiotilde.cl",
            sender_name="Estudio Tilde",
            color="#d6461c",
        ),
        Bill(
            key="abogados",
            company="Vergara & Soto Abogados",
            service="Honorarios por contrato de arriendo comercial",
            client_number="Causa 2026-118",
            amount=Decimal(950_000),
            issued=today,
            due=today + timedelta(days=14),
            filename=f"VergaraSoto_Honorarios_{today:%Y%m}.pdf",
            sender_email="cobranza@vergarasoto.cl",
            sender_name="Vergara & Soto Abogados",
            color="#3b3b3b",
        ),
    ]
    return {bill.key: bill for bill in bills}
