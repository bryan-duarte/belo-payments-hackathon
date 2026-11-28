class BillIntakeError(Exception):
    pass


class BillExtractionError(BillIntakeError):
    pass
