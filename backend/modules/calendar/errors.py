class CalendarError(Exception):
    pass


class CalendarItemNotFoundError(CalendarError):
    pass


class CalendarItemStateError(CalendarError):
    pass
