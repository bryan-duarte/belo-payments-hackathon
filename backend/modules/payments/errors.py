class PaymentsError(Exception):
    pass


class OperationNotFoundError(PaymentsError):
    pass


class OperationStateError(PaymentsError):
    pass
