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
