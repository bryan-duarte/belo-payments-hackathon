# MCP tools

| | |
|---|---|
| **What changes** | Each run loads that user's Belo tools. Read tools go straight to the LLM. Money tools are wrapped behind our rules engine and return Belo's approval link. |
| **Who notices** | The agent and the console user. |
| **Files** | ~3 new · 6 edited · 0 deleted |
| **Depends on** | [Belo connection](../02-belo-connection/spec.md), spike findings |

## Today → Proposed

**Today.** `BeloAgentTools` exposes `list_accounts`, `get_rules` and `request_payment` over the simulated bank.

**Proposed.** "Send 5 USDT to @ana" runs like this:
1. The LLM calls Belo's balance tool directly.
2. It calls our wrapped `transfer`. The rules engine says `EXECUTE`.
3. The wrapper calls Belo's transfer tool and gets an approval link.
4. The operation becomes `AWAITING_BELO`, and the console shows the link with a countdown.

## Files

| File | Change | What happens |
|---|---|---|
| `backend/modules/belo_gateway/token_auth.py` | `NEW` | `BeloTokenAuth(httpx.Auth)`. |
| `backend/modules/belo_gateway/session.py` | `NEW` | `open_belo_session(owner_id)`, an async context manager. |
| `backend/modules/belo_gateway/catalog.py` | `NEW` | `classify(tool) -> BeloToolKind` plus the money-tool argument mappers from the spike. |
| `backend/modules/agent/tools.py` | `EDIT` | Wrap money tools. Keep `get_rules`. Drop `list_accounts` (Belo has its own). |
| `backend/modules/agent/runner.py` | `EDIT` | Open the session around `build_belo_agent` + `stream_agent`. |
| `backend/modules/agent/agent.py` | `EDIT` | Track tool events by "is a Belo or wrapped tool", not by the fixed `BELO_TOOL_NAMES`. |
| `backend/modules/agent/service.py` | `EDIT` | `start_run` raises `BeloNotConnectedError` (→ 409) when there is no `connected` row. |
| `backend/contracts/payments.py` | `EDIT` | `OperationStatus.AWAITING_BELO`, `OperationRecord.belo_approval: BeloApproval \| None`. |
| `backend/contracts/agent.py` | `EDIT` | `RunEventType.BELO_APPROVAL`. |
| `backend/modules/prompts/belo_agent.py` | `EDIT` | Explain the two steps: our rules, then the user approves in Belo with the email code. Ask for small amounts. |

## Steps

- [ ] **1. `BeloTokenAuth`.** `async_auth_flow`: load the tokens. If they expire within 60 s, refresh under `pg_advisory_xact_lock(hash(owner_id))`, because two runs may refresh at once and Belo may rotate the refresh token. Send `Authorization: Bearer`. On a `401`, try one refresh and retry once. If that fails, `mark_needs_reconnect` and raise `BeloReconnectRequired`.
    - *Done when* tests cover expired → refreshed, and refresh-rejected → `needs_reconnect`.
- [ ] **2. `open_belo_session`.** `client = fastmcp.Client(mcp_url, auth=BeloTokenAuth(...))`, then `async with MCPAdapter(client) as adapter: yield await adapter.list_tools()`. One connection per run. Cache the tool list per owner for 5 min (`cache_mode="use"`).
    - *Done when* a run against the fake server lists its tools with one connection.
- [ ] **3. Classify.** Use the MCP annotations from `tool.metadata["mcp"]["tool"]["annotations"]`. `readOnlyHint=true` means `READ`. Names in the spike's money list mean `MONEY`. Anything else is `UNKNOWN`, which is logged and **not** given to the LLM.
- [ ] **4. Wrap money tools.** For each `MONEY` tool, build a `StructuredTool` with the same name and schema. Its coroutine:
    1. maps the args to a `PaymentRequest` (counterparty, amount, currency, kind: transfer / convert / pix);
    2. calls `PaymentsClient.request_payment`;
    3. `BLOCK` returns the explanation;
    4. `REVIEW` returns "waiting for your approval in the console";
    5. `EXECUTE` calls the real Belo tool and parses the approval link and its expiry.

    Keep the CER-60 rule of one money operation per run.
    - *Done when* a `BLOCK` verdict leaves the fake server's call log empty.
- [ ] **5. Approval after `REVIEW`.** `PaymentsService.approve` no longer executes the transfer itself. It calls a `BeloGatewayClient.execute(owner_id, tool, args)` that opens a short MCP session, then stores the link → `AWAITING_BELO`.
- [ ] **6. Confirmation.** Depends on the spike:
    - **(a)** If Belo has a status tool, a background poller (every 15 s, up to 15 min) moves the operation to `EXECUTED` or `EXPIRED`.
    - **(b)** If Belo uses URL elicitation, catch the interrupt and show its URL. Resume the paused tool call with `accept` when the poll or the user confirms.

    The run itself ends right after it shows the link. It must not hold the 120 s run timeout open for 15 minutes.

## Changes

```callstack [run "Send 5 USDT to @ana"]
 run_execution(run_id, owner_id, …)
 └── async with deps.belo.session(owner_id) as belo_tools      # BeloTokenAuth refreshes if needed
     ├── tools = read_tools(belo_tools) + wrap_money(belo_tools, payments) + [get_rules]
     └── stream_agent(build_belo_agent(model, tools, …))
         ├── belo.get_balances()                               # READ, passthrough
         └── transfer(to="@ana", amount="5", currency="USDT")  # wrapped
             ├── PaymentsClient.request_payment → EXECUTE
             ├── belo.transfer(...) → {approval_url, expires_at}
             └── events.belo_approval(url, expires_at)          # SSE → BeloApprovalCard
```

```python
# backend/modules/agent/tools.py  (orientative)
def wrap_money_tool(belo_tool: BaseTool, mapper: ArgsMapper, ctx: RunToolContext) -> BaseTool:
    async def guarded(**kwargs: object) -> str:
        request = mapper.to_payment_request(ctx.state, kwargs)
        operation = await ctx.payments.request_payment(request)
        if operation.status is not OperationStatus.EXECUTING:   # BLOCKED / PENDING_APPROVAL
            return _final(_verdict_payload(operation))
        result = await belo_tool.ainvoke(kwargs)
        approval = parse_belo_approval(result)
        await ctx.payments.mark_awaiting_belo(operation.id, approval)
        await ctx.events.belo_approval(approval)
        return _final({"approval_url": approval.url, "expires_at": approval.expires_at.isoformat()})
    return StructuredTool.from_function(coroutine=guarded, name=belo_tool.name,
                                        description=belo_tool.description,
                                        args_schema=belo_tool.args_schema)
```

> [!WARNING]
> A tool reply of "you don't have permission" means the user did not tick Operar. Map it to a plain message: "Reconnect Belo and tick Operar". Do not let the LLM retry it.
