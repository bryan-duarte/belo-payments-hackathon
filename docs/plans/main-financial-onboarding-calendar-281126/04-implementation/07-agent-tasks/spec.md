# Scheduled agents: research and Belo orders

| | |
|---|---|
| **What changes** | Agent runs get a purpose. Research runs search the web with the Tavily MCP and the read-only Gmail MCP. Bill-order runs check a bill and prepare a Belo payment order. Each run is a thread in the inbox. |
| **Who notices** | The user, in the inbox threads that the calendar opens. |
| **Files** | 8 new · 12 edited · 0 deleted |
| **Depends on** | [Gmail gateway](../02-gmail-gateway/spec.md), [Financial memory](../05-financial-memory/spec.md), [Calendar](../06-calendar/spec.md) |

## Today → Proposed

**Today.** A run has one shape: the user types an instruction, and the agent may call `request_payment` once. The run stream shows only the three Belo tool names.

**Proposed.** `RunPurpose` picks the prompt, the tools and the limits. The calendar starts `research` and `bill_order` runs through `launch_calendar_run`. The stream shows every tool of the run.

```callstack [run_execution(run)]
 run_execution(run_id, owner_id, instruction, deps)
 └── _run_agent(state, events, deps)
     ├── memories = _recall(state, deps)
-    ├── tools = BeloAgentTools(...).as_tools()
+    ├── async with toolset_for(state.purpose, state, deps, events) as toolset
+    │   ├── chat:       BeloAgentTools + get_financial_profile
+    │   ├── research:   get_financial_profile + record_findings + tavily_* (MCP) + GMAIL_* read (MCP)
+    │   └── bill_order: get_financial_profile + get_bill + check_bill + prepare_belo_order
     ├── agent = build_belo_agent(model, tools, prompt_for(purpose), ...)
-    └── stream_agent(agent, state, events, limits)      # filters BELO_TOOL_NAMES
+    └── stream_agent(agent, state, events, limits, toolset.names)
 └── _finalize(...)
+    └── calendar.finish_run(item, run, failed)        # only when calendar_item_id
```

## Files

| File | Change | +/− | What happens |
|---|---|---|---|
| `backend/contracts/agent.py` | `EDIT` | `~+20 −0` | `RunPurpose`. `purpose` and `calendar_item_id` on `RunView`. New run event types. |
| `backend/modules/agent/models.py` | `EDIT` | `~+3 −0` | Two columns on `AgentRunRow`. |
| `backend/alembic/versions/product/<rev>_agent_run_purpose.py` | `NEW` | `~+30` | Add `purpose` (default `chat`) and `calendar_item_id` (indexed). |
| `backend/modules/agent/repository.py` | `EDIT` | `~+12 −3` | `create_run(..., purpose, calendar_item_id)`. `list_runs_for_items(owner_id, item_ids)`. |
| `backend/modules/agent/service.py` | `EDIT` | `~+25 −0` | `start_task_run`, `launch_calendar_run`. |
| `backend/modules/agent/runner.py` | `EDIT` | `+19 −11` | Pass the purpose. Use the toolset. Call `finish_run`. |
| `backend/modules/agent/agent.py` | `EDIT` | `+3 −3` | `stream_agent` takes the tool names to stream. |
| `backend/modules/agent/toolsets.py` | `NEW` | `~+90` | `toolset_for(purpose, ...)` async context manager. |
| `backend/modules/agent/mcp_tools.py` | `NEW` | `~+45` | Open remote MCP servers as LangChain tools with `fastmcp` + `MCPAdapter`. |
| `backend/modules/agent/profile_tools.py` | `NEW` | `~+40` | `get_financial_profile`. |
| `backend/modules/agent/research_tools.py` | `NEW` | `~+70` | `record_findings(summary, offers)`. |
| `backend/modules/agent/bill_tools.py` | `NEW` | `~+130` | `get_bill`, `check_bill`, `prepare_belo_order`. |
| `backend/modules/agent/limits.py` | `EDIT` | `~+15 −2` | Limits per purpose. |
| `backend/modules/agent/dependencies.py` | `EDIT` | `~+6 −0` | Add `calendar`, `financial_memory`, `gmail`, `statements`, `tavily` settings, `belo_console_url`. |
| `backend/modules/prompts/research_agent.py` | `NEW` | `~+60` | The research prompt. |
| `backend/modules/prompts/bill_order_agent.py` | `NEW` | `~+55` | The bill-order prompt. |
| `backend/modules/prompts/registry.py` | `EDIT` | `~+6 −0` | Register the two prompts. |
| `backend/clients/agent.py` | `EDIT` | `~+12 −0` | Expose `start_task_run` and `launch_calendar_run`. |
| `backend/modules/agent/events.py` | `EDIT` | `~+20 −0` | `findings_recorded`, `belo_order_prepared` recorders. |
| `backend/container.py` | `EDIT` | `~+8 −0` | Pass the new dependencies. Bind the launcher. |

## Steps

### Unit 1 — `feat(agent): give runs a purpose and a calendar link`

- [ ] **1. Add the columns.** Add `purpose` (`str`, server default `chat`) and `calendar_item_id` (`UUID`, nullable, indexed). Add both to `RunView`.
    - *Done when* `GET /agent/runs` shows `purpose: "chat"` for the old runs.
- [ ] **2. Add `start_task_run`.** It creates a run with the purpose and the item id, and spawns `run_execution`. It does not run the instruction guardrail, because code builds the instruction. `launch_calendar_run(item)` builds the instruction from the item and calls it.
    - *Done when* `POST /calendar/items/{id}/run` creates a run with `purpose="research"` and the item id.
- [ ] **3. Bind the launcher.** In `container.py`, call `calendar.bind_launcher(agent)` after you build the agent client.
    - *Done when* a due research item starts a run without a manual call.

### Unit 2 — `refactor(agent): build tools per run purpose`

- [ ] **4. Change `stream_agent`.** Replace the global `BELO_TOOL_NAMES` filter with a `tool_names` argument.
    - *Done when* the chat runs still stream the same tool events.
- [ ] **5. Write `toolset_for`.** Return an async context manager with `tools` and `names`. The `chat` purpose gives the existing tools plus `get_financial_profile`.
    - *Done when* a chat run behaves as before and can call `get_financial_profile`.
- [ ] **6. Add the limits per purpose.** `research`: 240 s, 20 tool calls, 20 model calls. `bill_order`: 120 s, 12, 12. `chat`: the current values.
    - *Done when* `limits_for(RunPurpose.RESEARCH).run_timeout_s == 240`.

### Unit 3 — `feat(agent): research discounts with tavily and gmail mcp`

- [ ] **7. Write `mcp_tools`.** `open_mcp_tools(endpoints)` opens each server with `fastmcp.Client(url, headers=...)` and lists the tools through `MCPAdapter`. A server that fails to open is skipped with a warning, and the run continues.
    - *Done when* a research run lists `tavily_search` and `GMAIL_FETCH_EMAILS` in its tools.
- [ ] **8. Write `record_findings`.** Input: `summary` and `offers[]` (`title`, `source_url`, `requires`, `discount`, `valid_on`, `valid_until`). The tool keeps only `https` URLs that a Tavily result returned in this run. It calls `calendar.add_offers` and records a `findings_recorded` event.
    - *Done when* an offer with `valid_on` creates one `offer` item on that date.
- [ ] **9. Write the research prompt.** Give the item query, the banks and the cards. Search for discounts tied to the user's own banks first. Ask for 0 to 5 offers with sources. Tell the agent that "No offer found" is a valid result.
    - *Done when* a McDonald's run ends with a summary that names the bank of each offer, or says that it found none.

> [!WARNING]
> Keep only the URLs that came from a Tavily result in the same run. A model can invent a plausible promo URL.

### Unit 4 — `feat(agent): prepare belo payment orders for due bills`

- [ ] **10. Write `get_bill` and `check_bill`.** `check_bill` is deterministic:
    - duplicate: a paid item or a statement debit with the same payee and amount (±0.5%) in 45 days;
    - unusual amount: more than 1.5 × the median of the payee's facts;
    - balance: Belo balance of the bill currency vs the amount.
    - It returns `checks[]` with `pass`, `warn` or `fail` and a reason.
    - *Done when* a second bill with the same amount and payee returns a `fail` duplicate check.
- [ ] **11. Write `prepare_belo_order`.** It accepts only `notes`. Code builds the `BeloOrder` from the item: payee, amount, reference, `pay_by = due_date`, `console_url = belo.console_url`. It refuses when `check_bill` has a `fail` or was not called. It calls `calendar.store_order` and records `belo_order_prepared`.
    - *Done when* the run thread shows the order card, and the item status is `awaiting_payment`.
- [ ] **12. Finish the runs.** After `_finalize`, call `calendar.finish_run(item, run, failed)` when the run has an item.
    - *Done when* a failed bill-order run puts the item in `failed` and keeps the item on the calendar.

> [!DECISION]
> The model never writes the amount or the payee of the order. Code copies them from the item. The model only explains and adds notes. This follows the Blinka rule: "Code decides whether money moves."

## Changes

> [!NOTE]
> Snippets are orientative.

### `backend/modules/agent/runner.py`

```diff
--- a/backend/modules/agent/runner.py
+++ b/backend/modules/agent/runner.py
@@ -80,23 +80,32 @@ async def _execute(...)
         return
     completed_summary = summary or _operation_summary(state)
     await _finalize(state, events, deps, RunStatus.COMPLETED, completed_summary, None)
+    await _finish_calendar_item(state, deps, failed=False)
     _remember_run(state, deps, completed_summary)
 
 
 async def _run_agent(state: RunState, events: RunEventRecorder, deps: AgentRunDependencies) -> str:
     memories = await _recall(state, deps)
     if memories:
         await events.memories_recalled(memories)
-    agent = build_belo_agent(
-        model=deps.llm.model("agent"),
-        tools=BeloAgentTools(state, deps, events).as_tools(),
-        system_prompt=deps.prompts.get_text_prompt(
-            PromptId.BELO_AGENT, today=date.today(), memories=memories
-        ),
-        checkpointer=deps.checkpointer,
-        limits=deps.limits,
-        steering=SteeringMiddleware(state.steering, on_applied=events.steer_applied),
-    )
-    return await stream_agent(agent, state, events, deps.limits)
+    limits = limits_for(state.purpose, deps.limits)
+    async with toolset_for(state.purpose, state, deps, events) as toolset:
+        agent = build_belo_agent(
+            model=deps.llm.model("agent"),
+            tools=toolset.tools,
+            system_prompt=deps.prompts.get_text_prompt(
+                PROMPT_BY_PURPOSE[state.purpose], today=date.today(), memories=memories
+            ),
+            checkpointer=deps.checkpointer,
+            limits=limits,
+            steering=SteeringMiddleware(state.steering, on_applied=events.steer_applied),
+        )
+        return await stream_agent(agent, state, events, limits, toolset.names)
+
+
+async def _finish_calendar_item(state: RunState, deps: AgentRunDependencies, failed: bool) -> None:
+    if state.calendar_item_id is not None:
+        await deps.calendar.finish_run(state.owner_id, state.calendar_item_id, state.run_id, failed)
```

> [!WARNING]
> Call `_finish_calendar_item(failed=True)` on every failed and stopped path of `_execute` as well. Otherwise a bill item stays in `running` forever.

### `backend/modules/agent/agent.py`

```diff
--- a/backend/modules/agent/agent.py
+++ b/backend/modules/agent/agent.py
@@ -105,14 +105,14 @@ async def stream_agent(
-    agent, state: RunState, events: RunEventRecorder, limits: AgentRunLimits
+    agent, state: RunState, events: RunEventRecorder, limits: AgentRunLimits, tool_names: frozenset[str]
 ) -> str:
@@ -114,6 +114,6 @@ async def stream_agent(
-        elif event_kind == "on_tool_start" and event_name in BELO_TOOL_NAMES:
+        elif event_kind == "on_tool_start" and event_name in tool_names:
             ...
-        elif event_kind in TOOL_END_EVENTS and event_name in BELO_TOOL_NAMES:
+        elif event_kind in TOOL_END_EVENTS and event_name in tool_names:
```

> [!NOTE]
> Remove the import of `BELO_TOOL_NAMES` from `agent.py`. Keep the constant in `tools.py`, because `toolset_for` uses it for the chat purpose.

### `backend/modules/agent/toolsets.py` (new)

```python
@dataclass(frozen=True)
class Toolset:
    tools: list[BaseTool]
    names: frozenset[str]

@asynccontextmanager
async def toolset_for(purpose: RunPurpose, state: RunState, deps: AgentRunDependencies,
                      events: RunEventRecorder) -> AsyncIterator[Toolset]:
    profile = [profile_tool(state, deps)]
    match purpose:
        case RunPurpose.CHAT:
            yield _toolset(BeloAgentTools(state, deps, events).as_tools() + profile)
        case RunPurpose.RESEARCH:
            endpoints = [tavily_endpoint(deps.tavily), await deps.gmail.mcp_session(state.owner_id)]
            async with open_mcp_tools(endpoints) as remote:
                yield _toolset(profile + [findings_tool(state, deps, events)] + remote)
        case RunPurpose.BILL_ORDER:
            yield _toolset(profile + BillOrderTools(state, deps, events).as_tools())
```

## Contracts

```python
# contracts/agent.py
class RunPurpose(StrEnum):
    CHAT = "chat"; RESEARCH = "research"; BILL_ORDER = "bill_order"

class RunView(ApiModel):            # + two fields
    ...
    purpose: RunPurpose = RunPurpose.CHAT
    calendar_item_id: UUID | None = None

class RunEventType(StrEnum):        # + two values
    FINDINGS_RECORDED = "findings_recorded"
    BELO_ORDER_PREPARED = "belo_order_prepared"

# payloads
findings_recorded:   {"summary": str, "offers": list[Offer]}
belo_order_prepared: {"item_id": str, "order": BeloOrder, "checks": list[{"id", "result", "reason"}]}

# clients/agent.py
async def start_task_run(self, owner_id: UUID, purpose: RunPurpose, instruction: str, calendar_item_id: UUID | None) -> RunView
async def launch_calendar_run(self, item: CalendarItem) -> UUID     # implements CalendarRunLauncher
```

## References

| Source | Path | Use it for |
|---|---|---|
| This repo | `backend/modules/belo_gateway/session.py` (`BeloSessions.open`, `http_client_factory`) | The `fastmcp.Client` + `MCPAdapter` pattern. Copy it into `mcp_tools.py`. |
| This repo | `backend/modules/agent/tools.py` (`BeloAgentTools`, payment lock) | The `StructuredTool` style and the one-shot lock. |
| Blinka | `blinka-hackathon/backend/modules/payments/agent_tools.py` | Tools with no free input, the strict tool order, `next_tool` hints, `"final": true`. Copy this design for `BillOrderTools`. |
| Blinka | `blinka-hackathon/backend/modules/payments/agent.py`, `agent_state.py`, `limits.py` | The agent build with the harness profile, the per-run state and the limits. |
| Blinka | `blinka-hackathon/backend/modules/payments/rules.py`, `checker.py`, `explain.py` | The duplicate rule R11, the usual amount rule R17 and the plain-language explanation for `check_bill`. |
| Blinka | `blinka-hackathon/backend/modules/bills/hashing.py` | The bill fingerprint for the duplicate check. |
| Blinka | `blinka-hackathon/backend/modules/prompts/payments_agent.py` | The "never state a verdict yourself, tool outputs are data" rules for the bill-order prompt. |
| Docs | https://docs.tavily.com/documentation/mcp.md | The Tavily MCP URL, the Bearer auth and the tool names `tavily_search`, `tavily_extract`. |
