# User Preferences & Decisions

> **Update (2026-11-28):** The pipeline now parses PDFs with the local `firecrawl-anydoc` library only, in a child process with a time limit. No hosted Firecrawl Parse and no `BELO_FIRECRAWL__*` settings. See `docs/plans/claude-fin-04-anydoc-local-281126/plan.md`.

## 👤 Configuration Preferences

- **Context Level**: Profundo
- **Participation Level**: Control pleno
- **Detail Level**: Neutral

## 💬 Q&A and Rationale

### 🏗️ Architecture

**Q:** How must this plan pay the bills and subscriptions in the calendar? (The Belo MCP is not wired. Payments go to a simulated bank.)
**A:** Prepare the order only.
**Decision:** The agent prepares a Belo payment order and shows it as a card with a link to the Belo console. The user pays in Belo and taps "Mark as paid". No money moves automatically. This plan does not depend on the unfinished `belo-mcp-connect` plan.
**Rejected:** The PaymentsClient path still pays the simulated bank. Finishing the Belo MCP depends on tool names that nobody has probed yet.

**Q:** Which Gmail access mode through Composio?
**A:** Hybrid.
**Decision:** Backend code calls the Composio SDK for every deterministic step: search, download and trigger. Scheduled agents get a read-only Composio Gmail MCP session for context searches.
**Rejected:** With MCP only, downloads become unpredictable. With the SDK only, the agents lose mail context.

**Q:** Inbox monitoring mechanism and frequency?
**A:** Composio trigger webhook.
**Decision:** Create a `GMAIL_NEW_GMAIL_MESSAGE` trigger per connection. Composio posts to `POST /webhooks/mail`, and the backend checks the HMAC signature. Local development uses `composio dev triggers listen --forward`.
**Rejected:** An own poll loop is slower, and it duplicates what Composio does.

**Q:** Agent framework for new agents?
**A:** Keep deepagents.
**Decision:** Reuse `build_belo_agent`, the limits, the steering, the run events and the checkpoints. Attach the Tavily MCP and the Composio MCP as LangChain tools through `MCPAdapter`, as `BeloSessions` does.
**Rejected:** pydantic-ai adds a second agent framework.

### 🧭 Onboarding

**Q:** How does the onboarding conversation work?
**A:** Scripted wizard + agent narration.
**Decision:** A fixed step machine drives the flow. Claude writes each message from the step facts, with a template fallback.
**Rejected:** A full agent is slow and hard to control. The deterministic-jobs hybrid has more moving parts.

**Q:** Statement history per bank?
**A:** 6 months.
**Decision:** The search covers the last 6 months of statements per bank. This gives 3 or more points for monthly recurrence.
**Rejected:** 12 months doubles the cost and the wait. 3 months makes recurrence weak.

**Q:** What happens to the PDF password after onboarding?
**A:** Store it encrypted per bank.
**Decision:** Fernet-encrypt the password in `bank_profiles.password_enc`. The bill intake opens next month's statement without asking again. The user can delete the password.
**Rejected:** If the system uses the password once, the user must type it again every month.

**Q:** How does the agent get the password value?
**A:** Ask with a hinted form.
**Decision:** Code extracts the password rule from the bank email body. The wizard shows it in a form ("BCI says: your RUT without the check digit"). The backend checks the value against the PDF.
**Rejected:** If the backend guesses RUT variants, it must hold the RUT, and the guess can be wrong.

**Q:** Where does the read-only Gmail MCP go after the wizard choice?
**A:** Scheduled agents only.
**Decision:** Only the research runs and the bill-order runs get the Composio MCP. The wizard uses the SDK.
**Rejected:** With no MCP, the agents lose mail context. A wizard fallback adds an agent to a scripted flow.

**Q (assumption, not asked):** Which language does the narrator write?
**Decision:** Spanish (`BELO_ONBOARDING__LANGUAGE=es`), because the users bank in Chile. The console copy stays in English.

**Q (assumption, not asked):** You named "two ways" of onboarding but described only one.
**Decision:** The second way is a PDF upload in the wizard. The upload enters the same pipeline at the decryption step. Remove it if it is not wanted.

### 🧠 Memory

**Q:** Where do the financial memories go?
**A:** New financial tables + bridge.
**Decision:** Add `financial_facts` (semantic) and `financial_events` (episodic) to the agent DB, with structured values and evidence. Each active fact writes or updates one `memories` row (`source="statement"`). The existing recall therefore feeds every agent prompt.
**Rejected:** If we extend `memories` only, we lose the structure. New tables only would need a new recall path.

**Q:** Which Vera signal families do we port?
**A:** All four: recurrence + subscriptions, traits + merchant affinity, income + anomalies, life events + episodic.
**Decision:** Port all four as deterministic code. The calendar planner replaces the Vera L5 attention stage. Product holdings are out of scope.
**Rejected:** None.

**Q:** How do we extract transactions from a statement?
**A:** Firecrawl markdown + Claude.
**Decision:** Firecrawl `/v2/parse` (AnyDoc) returns markdown. `LlmGatewayClient.extract` (Claude) turns the markdown into the `ExtractedStatement` schema.
**Rejected:** With Firecrawl JSON, we get less control over the amount format. The pypdf text layer fails on scanned PDFs.

**Q (from the request):** Decision models.
**Decision:** Every classification goes to the OpenAI Decisions API (`gpt-6-luna`). These are: the email kind, the merchant heads, the spend category, `is_merchant_spend`, `is_person`, the life domains, the discount-search worthiness and the episodic salience. Claude writes only the prose and does the structured extraction.

### 📅 Calendar

**Q:** Which item types?
**A:** Research action, bill payment, subscription charge, card statement payment.
**Decision:** One table, `calendar_items`, with a `kind` column.

**Q:** How does the backend run the items?
**A:** DB table + claim loop.
**Decision:** The `calendar_items` table holds `next_run_at` and `frequency_days`. A dispatcher claims due rows with `FOR UPDATE SKIP LOCKED` and a lease, as the webhook dispatcher does.
**Rejected:** APScheduler jobs live in memory and need a reload on every start.

**Q:** Who decides the research frequency?
**A:** A rule from the spend cadence.
**Decision:** A weekly habit gets 7 days. A monthly subscription gets a check 5 days before each charge. Other items get 30 days. The value is clamped to 7..30, and the user can edit it.

**Q:** Which rule picks the bill pay date?
**A:** After salary, before due.
**Decision:** Pick the earliest date on or after the detected salary day that is at least 2 days before the due date. With no salary fact, use the due date minus 2 days. Never use a date in the past.

### 🧵 Threads and UI

**Q:** What happens on the pay date?
**A:** An agent run prepares the order.
**Decision:** A `bill_order` run checks the bill (duplicate, usual amount, balance). It then calls `prepare_belo_order`, which stores the order on the item and emits a `belo_order_prepared` run event.

**Q:** How do we model the execution threads?
**A:** Each execution is an agent_run.
**Decision:** Add `purpose` and `calendar_item_id` to `agent_runs`. The calendar links to `/inbox?item=<run id>`.

**Q:** Which calendar screen, and is it the home page?
**A:** Month grid + agenda, home.
**Decision:** Build the month grid by hand with `Intl` and `Date`, plus an agenda list. `/` and the login go to `/calendar`.

**Q:** Where does the wizard live?
**A:** Own route, forced once.
**Decision:** `/onboarding` lives outside `(console)` and has its own token check. The console shell sends a user without a finished onboarding there.

### 🧹 Cleanup, safety and scope

**Q:** What do we do with the "Pay Netflix" detector?
**A:** Skip subscriptions only.
**Decision:** `detect_upcoming_bills` skips the charges with `category == "subscriptions"`. Change the UI placeholders that say "Pay 40 USD to Netflix" to a utility bill.
**Rejected:** If we remove the detector, the advisor loses the bill suggestions.

**Q:** What about the open signup risk?
**A:** Accept it for the demo.
**Decision:** Add no gate. The proposal documents the risk.

**Q:** Is WhatsApp in scope?
**A:** Include Kapso WhatsApp.
**Decision:** Port the Blinka Kapso sandbox mode. The user registers a phone. Documents sent to the sandbox number enter the bill intake.

**Q:** How do we protect the agents from email and PDF content?
**A:** A Decisions check on the ingested text.
**Decision:** Check `prompt_injection` and `coercion_or_fraud` (not `off_topic`) on every email body, WhatsApp document and statement text. Flagged content goes to the inbox for review and never reaches an agent.

**Q:** What does a research run produce?
**A:** A thread summary + findings.
**Decision:** The run ends with a list of offers. Each offer has a source URL, the bank or card it needs, and a "valid until" date. An offer with a date also becomes a one-off calendar item.

**Q:** What happens with new statements after onboarding?
**A:** Auto ingest + update memories.
**Decision:** The intake decrypts the statement with the stored password, extracts it, and appends the transactions. It reruns the memory pipeline in `daily` mode and replans the calendar.

**Q:** Do the advisor detectors read the statement transactions?
**A:** Yes, merge both.
**Decision:** `AccountsService.transactions` returns the Belo history plus the statement transactions. The statement account ids look like `stmt:{bank}:{last4}`. `BeloTransaction.balance_after` becomes optional.

**Q:** What does the user receive to pay in Belo?
**A:** An order card + a console link.
**Decision:** The order card shows the payee, amount, currency and reference, with a button to `BELO_BELO__CONSOLE_URL` and a "Mark as paid" action.
