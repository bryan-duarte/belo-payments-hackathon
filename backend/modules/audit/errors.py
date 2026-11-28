class AuditError(Exception):
    pass


class AuditChainForkError(AuditError):
    """Another writer moved the chain head between our read and our insert."""
