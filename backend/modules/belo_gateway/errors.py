class BeloGatewayError(Exception):
    pass


class AccountNotFoundError(BeloGatewayError):
    pass


class CardNotFoundError(BeloGatewayError):
    pass


class InsufficientFundsError(BeloGatewayError):
    pass


class AccountCurrencyMismatchError(BeloGatewayError):
    pass


class BeloUnavailableError(BeloGatewayError):
    """Belo's OAuth metadata, registration or token endpoint did not answer as expected."""


class BeloTokenRequestError(BeloGatewayError):
    """Belo's token endpoint rejected a code exchange or a refresh."""

    def __init__(self, oauth_error: str | None) -> None:
        super().__init__(oauth_error or "token request failed")
        self.oauth_error = oauth_error


class BeloReconnectRequiredError(BeloGatewayError):
    """The user has no usable Belo connection: never connected, or Belo refused a refresh."""
