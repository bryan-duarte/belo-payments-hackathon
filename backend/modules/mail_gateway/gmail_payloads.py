from datetime import UTC, datetime
from typing import Any

from contracts.gmail import MailAttachment, MailMessage

EMAIL_ADDRESS_KEY = "emailAddress"
S3_URL_KEY = "s3url"
MESSAGES_KEY = "messages"
NEXT_PAGE_TOKEN_KEYS = ("nextPageToken", "next_page_token")
MILLISECONDS_PER_SECOND = 1000
MESSAGE_ID_KEYS = ("messageId", "message_id", "id")
THREAD_ID_KEYS = ("threadId", "thread_id")
SENDER_KEYS = ("sender", "from")
SUBJECT_KEYS = ("subject",)
BODY_KEYS = ("messageText", "message_text")
TIMESTAMP_KEYS = ("messageTimestamp", "message_timestamp", "internalDate")
ATTACHMENT_LIST_KEYS = ("attachmentList", "attachment_list")
ATTACHMENT_ID_KEYS = ("attachmentId", "attachment_id")
FILENAME_KEYS = ("filename", "name")
MIME_TYPE_KEYS = ("mimeType", "mime_type")


def find_string(tool_output: object, key: str) -> str | None:
    if isinstance(tool_output, dict):
        if isinstance(tool_output.get(key), str):
            return tool_output[key]
        nested_values = list(tool_output.values())
    elif isinstance(tool_output, list):
        nested_values = tool_output
    else:
        return None
    for nested_value in nested_values:
        found = find_string(nested_value, key)
        if found is not None:
            return found
    return None


def profile_email(tool_output: object) -> str | None:
    return find_string(tool_output, EMAIL_ADDRESS_KEY)


def find_s3url(tool_output: object) -> str | None:
    return find_string(tool_output, S3_URL_KEY)


def message_items(fetch_output: dict[str, Any]) -> list[dict[str, Any]]:
    messages = fetch_output.get(MESSAGES_KEY)
    if not isinstance(messages, list):
        return []
    return [message for message in messages if isinstance(message, dict)]


def next_page_token(fetch_output: dict[str, Any]) -> str | None:
    token = _first_text(fetch_output, NEXT_PAGE_TOKEN_KEYS)
    return token or None


def single_message(fetch_output: dict[str, Any]) -> dict[str, Any]:
    nested_messages = message_items(fetch_output)
    return nested_messages[0] if nested_messages else fetch_output


def parse_message(message_data: dict[str, Any]) -> MailMessage | None:
    message_id = _first_text(message_data, MESSAGE_ID_KEYS)
    received_at = parse_timestamp(_first_present(message_data, TIMESTAMP_KEYS))
    if not message_id or received_at is None:
        return None
    return MailMessage(
        message_id=message_id,
        thread_id=_first_text(message_data, THREAD_ID_KEYS) or None,
        sender=_first_text(message_data, SENDER_KEYS),
        subject=_first_text(message_data, SUBJECT_KEYS),
        body_text=_first_text(message_data, BODY_KEYS),
        received_at=received_at,
        attachments=_attachments(_first_present(message_data, ATTACHMENT_LIST_KEYS)),
    )


def parse_timestamp(raw_timestamp: object) -> datetime | None:
    if raw_timestamp is None:
        return None
    timestamp_text = str(raw_timestamp).strip()
    if timestamp_text.isdigit():
        return datetime.fromtimestamp(int(timestamp_text) / MILLISECONDS_PER_SECOND, tz=UTC)
    try:
        parsed = datetime.fromisoformat(timestamp_text)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _attachments(attachment_list: object) -> tuple[MailAttachment, ...]:
    if not isinstance(attachment_list, list):
        return ()
    parsed_attachments = []
    for attachment in attachment_list:
        if not isinstance(attachment, dict):
            continue
        attachment_id = _first_text(attachment, ATTACHMENT_ID_KEYS)
        filename = _first_text(attachment, FILENAME_KEYS)
        if not attachment_id or not filename:
            continue
        parsed_attachments.append(
            MailAttachment(
                attachment_id=attachment_id,
                filename=filename,
                mime_type=_first_text(attachment, MIME_TYPE_KEYS) or None,
            )
        )
    return tuple(parsed_attachments)


def _first_present(source: dict[str, Any], keys: tuple[str, ...]) -> object:
    for key in keys:
        if source.get(key) not in (None, ""):
            return source[key]
    return None


def _first_text(source: dict[str, Any], keys: tuple[str, ...]) -> str:
    found = _first_present(source, keys)
    return str(found) if found is not None else ""
