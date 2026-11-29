from decimal import Decimal
from enum import StrEnum

from contracts._base import ApiModel


class DemoScenarioKind(StrEnum):
    BILL_GMAIL = "bill_gmail"
    BILL_WHATSAPP = "bill_whatsapp"
    ADVISOR_SCAN = "advisor_scan"


class DemoScenarioRequest(ApiModel):
    kind: DemoScenarioKind
    bill_key: str | None = None


class DemoScenarioResult(ApiModel):
    kind: DemoScenarioKind
    message: str
    link: str | None = None


class DemoBill(ApiModel):
    key: str
    company: str
    service: str
    amount: Decimal


class DemoInfo(ApiModel):
    """What the demo panel shows: the fake data a judge may need to type."""

    holder_name: str
    email: str
    pdf_password: str
    bills: list[DemoBill]
    whatsapp_ready: bool


class DemoBeloAuthorize(ApiModel):
    operate: bool = False
