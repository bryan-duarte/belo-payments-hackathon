import ipaddress
import json
from uuid import UUID

import httpx

from contracts.events import DomainEventType
from contracts.webhooks import WEBHOOK_TEST_EVENT_TYPE, WebhookFormat
from modules.webhooks.errors import InvalidWebhookUrlError

SLACK_HOST = "hooks.slack.com"
SLACK_PATH_PREFIX = "/services/"
SECURE_SCHEMES = frozenset({"https"})
DEV_SCHEMES = frozenset({"http", "https"})
LOCAL_HOSTNAMES = frozenset({"localhost"})

EVENT_LABELS: dict[str, str] = {
    DomainEventType.RUN_STARTED: "El agente empezó una tarea",
    DomainEventType.RUN_COMPLETED: "El agente terminó una tarea",
    DomainEventType.RUN_FAILED: "Falló una tarea del agente",
    DomainEventType.OPERATION_PENDING_APPROVAL: "Pago esperando tu aprobación",
    DomainEventType.OPERATION_EXECUTED: "Pago realizado",
    DomainEventType.OPERATION_BLOCKED: "Pago bloqueado por tus reglas",
    DomainEventType.OPERATION_REJECTED: "Pago rechazado",
    DomainEventType.SUGGESTION_CREATED: "Nueva sugerencia del agente",
    DomainEventType.POLICY_UPDATED: "Reglas del agente actualizadas",
    DomainEventType.GMAIL_CONNECTED: "Gmail conectado",
    DomainEventType.MESSAGE_FLAGGED: "Mensaje retenido para revisión",
    DomainEventType.STATEMENT_INGESTED: "Estado de cuenta leído",
    DomainEventType.MEMORY_GENERATED: "Memorias financieras actualizadas",
    DomainEventType.CALENDAR_ITEM_CREATED: "Evento de calendario creado",
    DomainEventType.CALENDAR_ITEM_DUE: "Evento de calendario por vencer",
    DomainEventType.BILL_DETECTED: "Cuenta detectada",
    DomainEventType.BELO_ORDER_PREPARED: "Orden de pago Belo lista",
    DomainEventType.BELO_ORDER_PAID: "Orden de pago Belo pagada",
    DomainEventType.ONBOARDING_COMPLETED: "Configuración inicial completada",
    WEBHOOK_TEST_EVENT_TYPE: "Prueba de Belo Agent",
}


def event_label(event_type: str) -> str:
    return EVENT_LABELS.get(event_type, event_type)


def validate_url(raw_url: str, *, allow_insecure: bool) -> str:
    try:
        url = httpx.URL(raw_url.strip())
    except httpx.InvalidURL as error:
        raise InvalidWebhookUrlError("la URL del webhook no es válida") from error
    allowed_schemes = DEV_SCHEMES if allow_insecure else SECURE_SCHEMES
    if url.scheme not in allowed_schemes:
        raise InvalidWebhookUrlError("la URL del webhook debe usar https")
    if not url.host:
        raise InvalidWebhookUrlError("la URL del webhook necesita un host")
    if url.userinfo:
        raise InvalidWebhookUrlError("la URL del webhook no puede incluir credenciales")
    if not allow_insecure and _is_internal_host(url.host):
        raise InvalidWebhookUrlError("la URL del webhook debe apuntar a un host público")
    return str(url)


def detect_format(url: str) -> WebhookFormat:
    parsed = httpx.URL(url)
    is_slack = parsed.host == SLACK_HOST and parsed.path.startswith(SLACK_PATH_PREFIX)
    return WebhookFormat.SLACK if is_slack else WebhookFormat.GENERIC


def render_body(
    webhook_format: WebhookFormat, delivery_id: UUID, event: dict[str, object]
) -> bytes:
    if webhook_format is WebhookFormat.SLACK:
        body: dict[str, object] = _slack_body(event)
    else:
        body = _generic_body(delivery_id, event)
    return json.dumps(body, separators=(",", ":"), default=str).encode()


def _generic_body(delivery_id: UUID, event: dict[str, object]) -> dict[str, object]:
    return {
        "delivery_id": str(delivery_id),
        "event_id": event["event_id"],
        "type": event["type"],
        "occurred_at": event["occurred_at"],
        "owner_id": event["owner_id"],
        "subject_id": event.get("subject_id"),
        "summary": event["summary"],
        "data": event.get("payload", {}),
    }


def _slack_body(event: dict[str, object]) -> dict[str, object]:
    event_type = str(event["type"])
    summary = str(event["summary"])
    label = event_label(event_type)
    return {
        "text": f"{label}: {summary}",
        "blocks": [
            {"type": "header", "text": {"type": "plain_text", "text": label}},
            {"type": "section", "text": {"type": "mrkdwn", "text": summary}},
            {
                "type": "context",
                "elements": [
                    {"type": "mrkdwn", "text": f"`{event_type}` a las {event['occurred_at']}"}
                ],
            },
        ],
    }


def _is_internal_host(host: str) -> bool:
    if host.casefold() in LOCAL_HOSTNAMES or host.casefold().endswith(".localhost"):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return not address.is_global
