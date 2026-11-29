class DemoAccessError(Exception):
    pass


class OpenSignupDisabledError(DemoAccessError):
    pass


class DemoModeDisabledError(DemoAccessError):
    pass
