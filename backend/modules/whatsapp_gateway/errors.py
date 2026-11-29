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


class WhatsAppNotRegisteredError(WhatsAppError):
    pass


class KapsoSandboxError(WhatsAppError):
    pass


class WhatsAppBusinessUnavailableError(WhatsAppError):
    """Own numbers need a public webhook URL and a Kapso API key."""


class WhatsAppSetupMismatchError(WhatsAppError):
    """The Kapso redirect does not match the owner's setup link or number."""


class KapsoPlatformError(WhatsAppError):
    pass
