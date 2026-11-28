class AgentError(Exception):
    pass


class RunNotFoundError(AgentError):
    pass


class RunNotLiveError(AgentError):
    pass
