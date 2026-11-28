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
    DomainEventType.RUN_STARTED: "Agent run started",
    DomainEventType.RUN_COMPLETED: "Agent run completed",
    DomainEventType.RUN_FAILED: "Agent run failed",
    DomainEventType.OPERATION_PENDING_APPROVAL: "Payment waiting for your approval",
    DomainEventType.OPERATION_EXECUTED: "Payment executed",
    DomainEventType.OPERATION_BLOCKED: "Payment blocked by your rules",
    DomainEventType.OPERATION_REJECTED: "Payment rejected",
    DomainEventType.SUGGESTION_CREATED: "New suggestion from the agent",
    DomainEventType.POLICY_UPDATED: "Agent rules updated",
    DomainEventType.GMAIL_CONNECTED: "Gmail connected",
    DomainEventType.MESSAGE_FLAGGED: "Message held for review",
    DomainEventType.STATEMENT_INGESTED: "Bank statement read",
    DomainEventType.MEMORY_GENERATED: "Financial memories updated",
    DomainEventType.CALENDAR_ITEM_CREATED: "Calendar item created",
    DomainEventType.CALENDAR_ITEM_DUE: "Calendar item due",
    DomainEventType.BILL_DETECTED: "Bill detected",
    DomainEventType.BELO_ORDER_PREPARED: "Belo payment order ready",
    DomainEventType.BELO_ORDER_PAID: "Belo payment order paid",
    DomainEventType.ONBOARDING_COMPLETED: "Onboarding completed",
    WEBHOOK_TEST_EVENT_TYPE: "Test from Belo Agent",
}


def event_label(event_type: str) -> str:
    return EVENT_LABELS.get(event_type, event_type)


def validate_url(raw_url: str, *, allow_insecure: bool) -> str:
    try:
        url = httpx.URL(raw_url.strip())
    except httpx.InvalidURL as error:
        raise InvalidWebhookUrlError("the webhook URL is not valid") from error
    allowed_schemes = DEV_SCHEMES if allow_insecure else SECURE_SCHEMES
    if url.scheme not in allowed_schemes:
        raise InvalidWebhookUrlError("the webhook URL must use https")
    if not url.host:
        raise InvalidWebhookUrlError("the webhook URL needs a host")
    if url.userinfo:
        raise InvalidWebhookUrlError("the webhook URL cannot carry credentials")
    if not allow_insecure and _is_internal_host(url.host):
        raise InvalidWebhookUrlError("the webhook URL must point to a public host")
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
                    {"type": "mrkdwn", "text": f"`{event_type}` at {event['occurred_at']}"}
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
