class DemoModeError(Exception):
    """A demo-only path was asked for something it does not simulate."""


class NotADemoAccountError(DemoModeError):
    """A demo action was asked for by a real account."""


class DemoGmailMissingError(DemoModeError):
    """A bill by Gmail needs the simulated Gmail connected first."""


class DemoWhatsAppMissingError(DemoModeError):
    """A bill by WhatsApp needs the demo WhatsApp connected first."""
