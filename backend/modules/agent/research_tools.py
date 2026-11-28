import json
from datetime import date

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, Field

from contracts.calendar import Offer
from modules.agent.dependencies import AgentRunDependencies
from modules.agent.events import RunEventRecorder
from modules.agent.mcp_tools import normalize_url
from modules.agent.state import RunState

FINDINGS_TOOL_NAME = "record_findings"
FINDINGS_TOOL_DESCRIPTION = (
    "Record the result of this research ONCE: a short summary and 0 to 5 offers. Each offer "
    "needs a source_url that a tavily result returned in this run. An empty list means that you "
    "found no offer."
)
MAX_OFFERS = 5
SECURE_SCHEME = "https://"


class OfferInput(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    source_url: str = Field(max_length=2000)
    requires: str | None = Field(default=None, max_length=200)
    discount: str | None = Field(default=None, max_length=200)
    valid_on: date | None = None
    valid_until: date | None = None


def findings_tool(
    state: RunState, deps: AgentRunDependencies, events: RunEventRecorder
) -> BaseTool:
    async def record_findings(summary: str, offers: list[OfferInput]) -> str:
        if state.calendar_item_id is None:
            return _final({"error": "no_calendar_item"})
        kept, dropped = _sourced_offers(offers, state.seen_urls)
        if kept:
            await deps.calendar.add_offers(state.owner_id, state.calendar_item_id, kept)
        await events.findings_recorded(summary, kept)
        return _final({"recorded": len(kept), "dropped_unsourced": dropped})

    return StructuredTool.from_function(
        coroutine=record_findings,
        name=FINDINGS_TOOL_NAME,
        description=FINDINGS_TOOL_DESCRIPTION,
    )


def _sourced_offers(offers: list[OfferInput], seen_urls: set[str]) -> tuple[list[Offer], list[str]]:
    """Keep the https offers whose URL a search returned. A model can invent a promo URL."""
    kept: list[Offer] = []
    dropped: list[str] = []
    for offer in offers[:MAX_OFFERS]:
        url = normalize_url(offer.source_url)
        if url.startswith(SECURE_SCHEME) and url in seen_urls:
            kept.append(Offer(**{**offer.model_dump(), "source_url": url}))
        else:
            dropped.append(offer.title)
    return kept, dropped


def _final(payload: dict[str, object]) -> str:
    return json.dumps({**payload, "final": True}, ensure_ascii=False)
