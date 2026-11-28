# Console connect

| | |
|---|---|
| **What changes** | The console gets a "Belo account" page and shows Belo approval links inside runs. |
| **Who notices** | Every console user. |
| **Files** | ~3 new · ~5 edited · ~1 deleted |
| **Depends on** | [Belo connection](../02-belo-connection/spec.md), [MCP tools](../03-mcp-tools/spec.md) |

## Steps

- [ ] **1. `/belo` page.** Read `GET /belo/connection`.
    - **Disconnected:** a **Connect Belo** button. It calls `POST /belo/connect` with the JWT, then `window.location.assign(authorize_url)`.
    - **Connected:** a "Connected" tag, *Read* / *Operate* chips from `can_operate`, and **Disconnect**. Disconnect explains that Belo keeps access up to 15 min.
    - **`needs_reconnect`:** a warning and **Reconnect**.

    Read `?status=` and `?reason=` once and show a toast. Map Belo's known errors to the help table: wrong Google account, email not enabled for the hackathon, 429.
    - *Done when* the full round trip works on Bryan's machine.
- [ ] **2. `BeloApprovalCard`.** Render it on a `belo_approval` run event, and on operations in `AWAITING_BELO` in `/approvals`. It shows the amount, the destination, **Open in Belo** (`target="_blank" rel="noopener noreferrer"`) and an mm:ss countdown. At 0 it shows "Expired: ask the agent for a new quote". On `EXECUTED` it shows "Confirmed in Belo".
- [ ] **3. Connect gate.** On `/runs`, if the connection is not `connected`, disable the instruction box and link to `/belo`. Map a `409 belo_not_connected` from `POST /agent/runs` to the same banner.
- [ ] **4. Remove cards UI.** Remove the cards UI and `BalanceStrip`'s dependence on the seeded accounts. `BalanceStrip` now reads the same `/accounts` endpoint, which is Belo-backed.

> [!NOTE]
> Follow `frontend/DESIGN.md` and `AGENTS.md`. Keep the token out of URLs. The connect call is a `fetch` with the `Authorization` header, as the SSE route does.

> [!WARNING]
> Coordinate with the Inbox UI thread (CER-65), which adds nickname login and an SSE inbox. Only the nav in `ConsoleShell.tsx` overlaps. Rebase on it and add the "Belo account" entry there.
