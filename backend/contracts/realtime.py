from datetime import datetime

from contracts._base import StrictModel


class RealtimeEvent(StrictModel):
    channel: str
    type: str
    payload: dict[str, object]
    at: datetime
