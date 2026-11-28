from collections.abc import Iterable

from langchain_core.tools import BaseTool

from contracts.belo import BeloToolKind

# Filled from the probe's belo-tools.json. Until then, only annotations decide, and a
# tool without a read-only hint never reaches the LLM.
KNOWN_MONEY_TOOLS: frozenset[str] = frozenset()


def classify(tool: BaseTool, money_tools: Iterable[str] = KNOWN_MONEY_TOOLS) -> BeloToolKind:
    if tool.name in frozenset(money_tools):
        return BeloToolKind.MONEY
    annotations = _annotations(tool)
    if annotations.get("destructive_hint") is True:
        return BeloToolKind.MONEY
    if annotations.get("read_only_hint") is True:
        return BeloToolKind.READ
    return BeloToolKind.UNKNOWN


def _annotations(tool: BaseTool) -> dict[str, object]:
    mcp_metadata = (tool.metadata or {}).get("mcp") or {}
    return (mcp_metadata.get("tool") or {}).get("annotations") or {}
