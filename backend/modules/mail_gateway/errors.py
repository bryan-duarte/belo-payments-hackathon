class MailGatewayError(Exception):
    pass


class GmailNotConnectedError(MailGatewayError):
    pass


class GmailAlreadyConnectedError(MailGatewayError):
    pass


class GmailProviderError(MailGatewayError):
    def __init__(self, operation: str, provider_error: object = None) -> None:
        super().__init__(f"{operation} failed")
        self.operation = operation
        self.provider_error = provider_error


class WebhookSignatureError(MailGatewayError):
    pass


class GmailAttachmentTooLargeError(MailGatewayError):
    def __init__(self, max_bytes: int) -> None:
        super().__init__(f"attachment is larger than {max_bytes} bytes")
        self.max_bytes = max_bytes
