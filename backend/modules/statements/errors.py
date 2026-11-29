class StatementsError(Exception):
    pass


class WrongPdfPasswordError(StatementsError):
    pass


class StatementParseError(StatementsError):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class UnknownBankError(StatementsError):
    def __init__(self, slug: str) -> None:
        super().__init__(f"unknown bank {slug}")
        self.slug = slug


class StatementNotFoundError(StatementsError):
    pass


class StatementTooLargeError(StatementsError):
    pass


class StatementNotRetryableError(StatementsError):
    pass


class UploadFileLimitError(StatementsError):
    pass


class UploadBankLimitError(StatementsError):
    pass
