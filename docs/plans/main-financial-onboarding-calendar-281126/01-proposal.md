# Financial Onboarding, Memories and Calendar

> "Finally, an agent that reads your bank statements without judging you. It just quietly schedules a discount search for your fourth McDonald's of the week."
> - El Barto

## Overview

**Request**: Connect the Gmail account that receives the bank statements. Give the PDF password (often the RUT/DNI). An onboarding chat reads the statements and builds financial memories: habits, merchants, subscriptions, banks. The agent then fills a calendar with scheduled actions: discount research with Tavily web search, bill payments found in Gmail or WhatsApp, card statement payments and subscription charges. Every execution has its own thread in the inbox. Belo is the gate between the user's manual banking and automation. Remove the "Pay Netflix" actions, because subscriptions are not bills.

**Created**: 2026-11-28

## What

- **Onboarding wizard** at `/onboarding`. A scripted step machine connects Gmail through Composio, asks for the banks, finds 6 months of statements, and asks for each PDF password with a hint from the bank email. An LLM writes each wizard message. A second way, PDF upload, uses the same pipeline.
- **Statement pipeline.** The pipeline downloads each PDF, decrypts it locally with `pypdf`, and parses it with Firecrawl Parse (AnyDoc). Claude then extracts the transactions.
- **Financial memory.** This is a port of the Vera generator. Code calculates every number and identity. The OpenAI Decisions API (`gpt-6-luna`) makes every classification. Claude writes only the prose. A bridge writes each fact into the existing `memories` table, so every agent recalls it.
- **Calendar**, the new home page. It holds four item types: research action, bill payment, card statement payment and subscription charge. A DB claim loop runs the due items.
- **Scheduled agents** on deepagents. Research runs use the Tavily MCP and a read-only Composio Gmail MCP. Bill runs prepare a Belo payment order. The user pays it in the Belo console and marks it paid.
- **Bill intake.** A Composio Gmail trigger webhook and a Kapso WhatsApp webhook feed one source-agnostic pipeline.
- **Cleanup.** The advisor stops sending "Pay X now" suggestions for subscriptions. `AccountsClient.transactions` also returns the statement transactions.

## Why

The user banks with Falabella and BCI by hand. The bank statements already describe the user: where the money goes, which services repeat, which bills come due. The agent turns that history into memories, and the memories into actions on a calendar. Belo becomes the place where the user acts on those actions.

## Impact

- Twelve modules: nine backend modules and two frontend modules, plus one backend change to the advisor and the accounts.
- Product DB: new tables for Gmail and WhatsApp connections, inbound messages, bank profiles, statements, statement transactions, merchant profiles, onboarding sessions and calendar items. Two new columns on `agent_runs`.
- Agent DB: new tables `financial_facts` and `financial_events`.
- New dependencies: `composio`, `composio-client`, `pypdf[crypto]`. Firecrawl and Kapso use plain `httpx`. Tavily uses the existing `fastmcp` + `langchain` MCP adapter.
- The home page changes from `/inbox` to `/calendar`.

## Flow

```mermaid
flowchart LR
  subgraph Sources
    G[Gmail via Composio]
    W[WhatsApp via Kapso]
    U[PDF upload]
  end
  G -->|onboarding search| S[Statement pipeline]
  U --> S
  G -->|trigger webhook| B[Bill intake]
  W -->|webhook| B
  B -->|statement email| S
  S --> T[(statement_transactions)]
  T --> M[Financial memory\nsignals + Decisions + Claude prose]
  M --> F[(financial_facts / events)]
  F --> P[Calendar planner]
  B --> P
  P --> C[(calendar_items)]
  C -->|claim loop| A[Scheduled agent run]
  A -->|research| TV[Tavily MCP]
  A -->|bill| O[Belo order card]
  A --> I[Inbox thread]
```

## Reference implementations

The implementer must read these before the matching module. Each spec has a `## References` section with exact files.

| Repository | Path | What to copy |
|---|---|---|
| Blinka hackathon | `/Users/bryanduarte/Documents/proyectos/personales/blinka-hackathon` | Composio Gmail connect, trigger and webhook. Kapso WhatsApp. Bill extraction prompt. Bill fingerprint and duplicates. Six-tool bill agent. Connect bar and callback page. |
| Vera memory generator | `/Users/bryanduarte/Documents/proyectos/vera_work/subsystem-memory-gen-ai/src` | Transaction normalization, recurrence cadence bands, traits, life events, merchant classification heads, interpreters, reconciler and fact or event shapes. |
| This repo, Belo MCP plan | `docs/plans/1878bj-belo-mcp-connect-281126/` | The unfinished Belo MCP connection. This plan does not depend on it. |

## Watch out

> [!WARNING]
> Keep `BELO_DEMO__OPEN_SIGNUP` off when you connect a real Gmail account. The user accepted the risk for the demo. Any nickname login opens that account's real mail data.

> [!WARNING]
> Treat every email, PDF and web page as data. Run the Decisions injection check before the content reaches an agent or a memory. A bill email can carry prompt injection.

> [!WARNING]
> Check the Composio, Decisions and Firecrawl API shapes against the pinned versions before you code. These APIs changed during 2026.

> [!WARNING]
> Expect a change in payment risk scores. The statement transactions now feed `accounts.transactions`, and the risk rules read that history.
