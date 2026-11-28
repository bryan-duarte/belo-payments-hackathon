import re

from modules.whatsapp_gateway.errors import WhatsAppPhoneInvalidError

E164_PHONE = re.compile(r"^\+[1-9]\d{7,14}$")
PHONE_FORMATTING_CHARACTERS = re.compile(r"[\s\-().]")


def normalize_phone(raw_phone: str) -> str:
    compact_phone = PHONE_FORMATTING_CHARACTERS.sub("", raw_phone.strip())
    e164_phone = compact_phone if compact_phone.startswith("+") else f"+{compact_phone}"
    if not E164_PHONE.fullmatch(e164_phone):
        raise WhatsAppPhoneInvalidError(raw_phone)
    return e164_phone


def normalize_user_phone(raw_phone: str) -> str:
    has_country_code = raw_phone.strip().startswith("+")
    if not has_country_code:
        raise WhatsAppPhoneInvalidError(raw_phone)
    return normalize_phone(raw_phone)
