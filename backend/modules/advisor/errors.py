class AdvisorError(Exception):
    pass


class SuggestionNotFoundError(AdvisorError):
    pass


class SuggestionStateError(AdvisorError):
    pass
