class OnboardingError(Exception):
    pass


class FormNotOpenError(OnboardingError):
    pass


class OnboardingStepError(OnboardingError):
    pass


class UnofferedBankError(OnboardingStepError):
    pass
