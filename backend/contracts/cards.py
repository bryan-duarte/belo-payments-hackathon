from contracts._base import StrictModel


class CardView(StrictModel):
    card_id: str
    label: str
    last4: str
    frozen: bool
