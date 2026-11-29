import json

from langchain_core.tools import BaseTool, StructuredTool

from modules.agent.dependencies import AgentRunDependencies
from modules.agent.state import RunState

PROFILE_TOOL_NAME = "get_financial_profile"
PROFILE_TOOL_DESCRIPTION = (
    "Muestra lo que Belo sabe de las finanzas del usuario: bancos, tarjetas, suscripciones, "
    "comercios principales, proporción del gasto por categoría, día de pago del sueldo y los "
    "hechos principales. Solo lectura."
)
PROFILE_MAX_FACTS = 20


def profile_tool(state: RunState, deps: AgentRunDependencies) -> BaseTool:
    async def get_financial_profile() -> str:
        profile = await deps.financial_memory.profile(state.owner_id)
        summary = profile.model_dump(mode="json", exclude={"facts", "recent_events"})
        summary["facts"] = [fact.statement for fact in profile.facts[:PROFILE_MAX_FACTS]]
        return json.dumps(summary, ensure_ascii=False)

    return StructuredTool.from_function(
        coroutine=get_financial_profile,
        name=PROFILE_TOOL_NAME,
        description=PROFILE_TOOL_DESCRIPTION,
    )
