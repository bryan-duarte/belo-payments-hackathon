class WhatsAppError(Exception):
    pass


class WhatsAppPhoneInvalidError(WhatsAppError):
    pass


class WhatsAppPhoneTakenError(WhatsAppError):
    pass
