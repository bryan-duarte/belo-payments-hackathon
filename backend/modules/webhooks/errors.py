class WebhooksError(Exception):
    pass


class WebhookNotFoundError(WebhooksError):
    pass


class InvalidWebhookUrlError(WebhooksError):
    pass
