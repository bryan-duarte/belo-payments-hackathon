class WhatsAppError(Exception):
    pass


class WhatsAppPhoneInvalidError(WhatsAppError):
    pass


class WhatsAppPhoneTakenError(WhatsAppError):
    pass


class WhatsAppSignatureError(WhatsAppError):
    pass


class KapsoMediaError(WhatsAppError):
    pass
