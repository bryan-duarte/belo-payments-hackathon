# Calendar: items, planner, API and dispatcher

| | |
|---|---|
| **What changes** | The agent puts every planned action on a calendar: research actions, bill payments, card statement payments and subscription charges. A loop starts the due items as agent runs. |
| **Who notices** | The user, on the new calendar board ([Calendar UI](../12-calendar-ui/spec.md)). |
| **Files** | 13 new · 4 edited · 0 deleted |
| **Depends on** | [Foundation](../01-foundation/spec.md), [Statement pipeline](../04-statements/spec.md), [Financial memory](../05-financial-memory/spec.md) |

## Today → Proposed

**Today.** The advisor makes one-shot suggestions once a day. No item has a date, a frequency or a thread history.

**Proposed.** `calendar_items` holds one row per planned thing. The planner writes the rows from the financial profile and the statements. The dispatcher claims the due rows with `FOR UPDATE SKIP LOCKED` and starts a run through a launcher port.

| Kind | Source | Date shown | Runs an agent? |
|---|---|---|---|
| `research` | Planner (top merchants, subscriptions with promos) | Each `next_run_at`, every `frequency_days` | Yes, purpose `research` |
| `bill` | [Bill intake](../08-bill-intake/spec.md) | `planned_date` and `due_date` | Yes on `planned_date`, purpose `bill_order` |
| `card_statement` | Planner, from extracted statements | `planned_date` and `due_date` | Yes on `planned_date`, purpose `bill_order` |
| `subscription` | Planner, from subscription facts | `expected_next`, every cadence | No. Information only. |
| `offer` | A research run ("2x1 on Tuesday with BCI") | `valid_on` | No |

```services
service Planner "calendar planner"
service Items "calendar_items"
  state due = 0
service Dispatcher "claim loop"
service Agent "agent runs"

start "Onboarding finished"
  > The planner reads the profile and the statements.

step "Plan"
  Planner -> Items: upsert by fingerprint
  Items.due = 0

step "A research item is due"
  Items.due = 1
  Dispatcher -> Items: claim (SKIP LOCKED, lease 10 min)
  Dispatcher -> Agent: launch(research, item)

step "Run finished"
  Agent -> Items: last_run_id, next_run_at += frequency
  Items.due = 0
```

## Files

| File | Change | +/− | What happens |
|---|---|---|---|
| `backend/contracts/calendar.py` | `NEW` | `~+150` | Item, entry, order, update and launcher DTOs. |
| `backend/modules/calendar/models.py` | `NEW` | `~+45` | `CalendarItemRow`. |
| `backend/modules/calendar/repository.py` | `NEW` | `~+170` | Upsert by fingerprint, window query, `claim_due`, run bookkeeping. |
| `backend/modules/calendar/rules.py` | `NEW` | `+43` | `research_frequency_days`, `planned_pay_date`. |
| `backend/modules/calendar/planner.py` | `NEW` | `~+150` | Profile + statements → item drafts. |
| `backend/modules/calendar/projection.py` | `NEW` | `~+80` | Expand recurring items and past runs into dated entries. |
| `backend/modules/calendar/dispatcher.py` | `NEW` | `~+70` | Wake-or-poll loop, claim, launch, release. |
| `backend/modules/calendar/launcher.py` | `NEW` | `~+20` | `CalendarRunLauncher` Protocol. |
| `backend/modules/calendar/service.py` | `NEW` | `~+170` | `plan`, `window`, `item`, `update`, `mark_paid`, `run_now`, `upsert_bill`, `add_offers`, `store_order`, `bind_launcher`. |
| `backend/modules/calendar/errors.py` | `NEW` | `~+15` | `CalendarItemNotFoundError`, `CalendarItemStateError`. |
| `backend/clients/calendar.py` | `NEW` | `~+55` | `CalendarClient` facade. |
| `backend/api/routers/calendar.py` | `NEW` | `~+70` | The calendar endpoints. |
| `backend/alembic/versions/product/<rev>_calendar_items.py` | `NEW` | `~+50` | Create `calendar_items`. |
| `backend/alembic/env.py` | `EDIT` | `~+1 −0` | Add `modules.calendar.models`. |
| `backend/api/routers/__init__.py` | `EDIT` | `~+2 −0` | Mount `calendar_router`. |
| `backend/api/app.py` | `EDIT` | `+3 −0` | Spawn the dispatcher. Map the errors. |
| `backend/container.py` | `EDIT` | `~+10 −0` | Build `CalendarClient`. Bind the launcher after the agent client exists. |

## Steps

### Unit 1 — `feat(calendar): store calendar items`

- [ ] **1. Add the table.** See Contracts. Unique on `(owner_id, fingerprint)`. Add a partial index on `next_run_at` where the status is `scheduled`.
    - *Done when* the migration creates `calendar_items` and the index.
- [ ] **2. Add the repository.** `upsert(draft)` keeps the user edits (`frequency_days`, `paused`, `planned_date` when `user_edited`) on conflict.
    - *Done when* a replan does not reset a frequency that the user changed.

### Unit 2 — `feat(calendar): plan items from the financial profile`

- [ ] **3. Write the rules.** Use the functions in Changes.
    - *Done when* today is 20 November, the salary day is 25 and the due date is 5 December, and the result is 25 November. Without a salary day, the result is 3 December. With a due date of 21 November, the result is today.
- [ ] **4. Write the planner.**
    - Subscription facts give `subscription` items.
    - Extracted statements with a future `due_date` give `card_statement` items.
    - Merchants with `discount_worthy` ≥ 0.6 give `research` items. Sort them by monthly spend and keep `research_max_items`.
    - A subscription with `discount_worthy` ≥ 0.6 gives a research item 5 days before each charge.
    - *Done when* a profile with Netflix, McDonald's and a BCI statement gives 1 subscription, 2 research and 1 card statement items.
- [ ] **5. Write the research query.** Each research item stores `details.query`: merchant, spend category, the user's banks and cards, and the country "Chile". The agent receives it in its instruction.
    - *Done when* the McDonald's item holds `{"merchant": "McDonald's", "banks": ["BCI", "Falabella"], ...}`.

> [!WARNING]
> Never plan a `research` item for a merchant that `is_person` marks as a person. Transfers to people are not offers.

### Unit 3 — `feat(calendar): expose the calendar window and item actions`

- [ ] **6. Write the projection.** `window(owner_id, start, end)` returns past runs (from `agent_runs.calendar_item_id`), future research occurrences, subscription dates, bill and statement planned dates and due dates. Sort the entries by date.
    - *Done when* a 6-week window shows 6 weekly occurrences of a weekly research item.
- [ ] **7. Add the router.**
    - `GET /calendar?start=&end=`
    - `GET /calendar/items/{id}`
    - `PATCH /calendar/items/{id}`
    - `POST /calendar/items/{id}/paid`
    - `POST /calendar/items/{id}/run`
    - `POST /calendar/plan`
    - *Done when* `PATCH {frequency_days: 14}` moves the next occurrences.

### Unit 4 — `feat(calendar): dispatch due items as agent runs`

- [ ] **8. Write the claim.** Select `status='scheduled' AND next_run_at <= now() AND (lease_until IS NULL OR lease_until < now())`. Use `FOR UPDATE SKIP LOCKED LIMIT 10`. Set `lease_until = now() + lease_s`.
    - *Done when* two dispatcher loops never claim the same row.
- [ ] **9. Write the dispatcher.** For each claimed row, call `launcher.launch(item)`. Store `last_run_id`. For `research`, set `next_run_at += frequency_days`. For `bill` and `card_statement`, set the status to `running`.
    - *Done when* a research item with `next_run_at` in the past starts one run and moves its next date.
- [ ] **10. Start the dispatcher.** In the lifespan, spawn `calendar.run_dispatcher()` when `calendar.enabled` is true. Until a launcher is bound, the dispatcher claims nothing and logs `calendar_launcher_missing` once. [Scheduled agents](../07-agent-tasks/spec.md) binds the launcher.
    - *Done when* the backend starts with the dispatcher, and the logs show `calendar_dispatcher_started`.

> [!WARNING]
> Start the bill runs at 09:00 local time (`calendar.timezone`), not at midnight UTC. Set `next_run_at` from `planned_date` at 09:00 in that zone.

## Changes

> [!NOTE]
> Snippets are orientative.

### `backend/modules/calendar/rules.py` (new)

```diff
--- /dev/null
+++ b/backend/modules/calendar/rules.py
@@ -0,0 +1,43 @@
+import calendar as month_calendar
+from datetime import date, timedelta
+
+from contracts.financial_memory import Cadence
+
+WEEKLY_HABIT_MAX_GAP_DAYS = 10
+SUBSCRIPTION_LEAD_DAYS = 5
+DEFAULT_FREQUENCY_DAYS = 30
+MIN_FREQUENCY_DAYS = 7
+MAX_FREQUENCY_DAYS = 30
+
+
+def research_frequency_days(median_gap_days: float | None, cadence: Cadence | None) -> int:
+    if cadence is Cadence.MONTHLY:
+        return DEFAULT_FREQUENCY_DAYS
+    if median_gap_days is not None and median_gap_days <= WEEKLY_HABIT_MAX_GAP_DAYS:
+        return MIN_FREQUENCY_DAYS
+    return DEFAULT_FREQUENCY_DAYS
+
+
+def first_subscription_check(expected_charge: date, today: date) -> date:
+    return max(today, expected_charge - timedelta(days=SUBSCRIPTION_LEAD_DAYS))
+
+
+def planned_pay_date(due: date, today: date, salary_day: int | None, buffer_days: int) -> date:
+    """Earliest day on or after payday that keeps `buffer_days` before the due date."""
+    latest = due - timedelta(days=buffer_days)
+    if latest <= today:
+        return today
+    if salary_day is None:
+        return latest
+    payday = _payday_on_or_before(latest, salary_day)
+    return max(today, payday) if payday <= latest else latest
+
+
+def _payday_on_or_before(limit: date, salary_day: int) -> date:
+    year, month = limit.year, limit.month
+    for _ in range(2):
+        day = min(salary_day, month_calendar.monthrange(year, month)[1])
+        if (candidate := date(year, month, day)) <= limit:
+            return candidate
+        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
+    return limit
```

> [!DECISION]
> `planned_pay_date` picks the latest payday on or before the last safe day. Money is in the account, and the bill is not late. A payday in the past gives today.

### `backend/api/app.py`

```diff
--- a/backend/api/app.py
+++ b/backend/api/app.py
@@ -65,4 +65,7 @@ async def lifespan(app: FastAPI) -> AsyncIterator[None]:
         registry.spawn(WEBHOOK_DISPATCHER_TASK_ID, clients.webhooks.run_dispatcher())
+        await clients.statements.sweep_unfinished()
+        if settings.calendar.enabled:
+            registry.spawn(CALENDAR_DISPATCHER_TASK_ID, clients.calendar.run_dispatcher())
         await clients.belo_connection.sweep_expired_states()
         app.state.clients = clients
```

> [!NOTE]
> The `sweep_unfinished` line belongs to [Statement pipeline](../04-statements/spec.md) Unit 4. This diff shows the final state.

## Contracts

```python
# contracts/calendar.py
class CalendarItemKind(StrEnum):
    RESEARCH = "research"; BILL = "bill"; CARD_STATEMENT = "card_statement"
    SUBSCRIPTION = "subscription"; OFFER = "offer"

class CalendarItemStatus(StrEnum):
    SCHEDULED = "scheduled"; RUNNING = "running"; AWAITING_PAYMENT = "awaiting_payment"
    PAID = "paid"; DONE = "done"; PAUSED = "paused"; CANCELLED = "cancelled"; FAILED = "failed"

class BeloOrder(StrictModel):                 # stored on the item, shown as the order card
    payee: str; amount: Money; reference: str | None
    pay_by: date; console_url: str; notes: list[str]
    prepared_by_run: UUID; prepared_at: datetime

class Offer(StrictModel):                      # from a research run
    title: str; source_url: str; requires: str | None   # "Tarjeta BCI"
    discount: str | None; valid_on: date | None; valid_until: date | None

class CalendarItem(ApiModel):                  # table calendar_items
    id: UUID; kind: CalendarItemKind; status: CalendarItemStatus
    title: str; subject_key: str | None; payee: str | None
    amount: Money | None; due_date: date | None; planned_date: date | None
    next_run_at: datetime | None; frequency_days: int | None
    last_run_id: UUID | None; last_run_at: datetime | None
    source: str; source_ref: str | None; fingerprint: str
    details: dict[str, object]; order: BeloOrder | None
    user_edited: bool; created_at: datetime; updated_at: datetime

class CalendarEntry(ApiModel):
    item_id: UUID; kind: CalendarItemKind; on: date
    marker: Literal["run", "planned", "due", "charge", "offer"]
    title: str; amount: Money | None; status: CalendarItemStatus
    run_id: UUID | None; is_projection: bool

class CalendarWindow(ApiModel):
    start: date; end: date; entries: list[CalendarEntry]

class CalendarItemUpdate(ApiModel):
    frequency_days: int | None = Field(default=None, ge=7, le=90)
    planned_date: date | None = None
    paused: bool | None = None

class BillDraft(StrictModel):                  # from bill intake
    payee: str; amount: Money; due_date: date; reference: str | None
    source_ref: str; fingerprint: str; details: dict[str, object]

# modules/calendar/launcher.py
class CalendarRunLauncher(Protocol):
    async def launch_calendar_run(self, item: CalendarItem) -> UUID: ...

# clients/calendar.py
async def plan(self, owner_id: UUID) -> list[CalendarItem]
async def window(self, owner_id: UUID, start: date, end: date) -> CalendarWindow
async def item(self, owner_id: UUID, item_id: UUID) -> CalendarItem
async def update(self, owner_id: UUID, item_id: UUID, change: CalendarItemUpdate) -> CalendarItem
async def mark_paid(self, owner_id: UUID, item_id: UUID) -> CalendarItem
async def run_now(self, owner_id: UUID, item_id: UUID) -> UUID
async def upsert_bill(self, owner_id: UUID, draft: BillDraft, salary_day: int | None) -> CalendarItem
async def add_offers(self, owner_id: UUID, item_id: UUID, offers: list[Offer]) -> list[CalendarItem]
async def store_order(self, owner_id: UUID, item_id: UUID, order: BeloOrder) -> CalendarItem
async def finish_run(self, owner_id: UUID, item_id: UUID, run_id: UUID, failed: bool) -> None
def bind_launcher(self, launcher: CalendarRunLauncher) -> None
```

## References

| Source | Path | Use it for |
|---|---|---|
| This repo | `backend/modules/webhooks/repository.py` (`claim_due`, `LEASE_MARGIN_S`) and `backend/modules/webhooks/service.py` (`run_dispatcher`) | The lease claim and the wake-or-poll loop. Copy them. |
| This repo | `backend/modules/advisor/detectors.py` (`recurring_charges`, `_is_monthly_gap`) | The old recurrence. The planner reads facts and does not call it. |
| Vera | `vera_work/subsystem-memory-gen-ai/src/services/deterministic/attention_builder.py` | The timeliness score (≤ 7 days, ≤ 21 days) and the cooldown ideas for the research selection. |
| Vera | `vera_work/subsystem-memory-gen-ai/src/services/llm/attention_interpreter.py` | The "reminder only for `commitment_kind=bill`" rule. The planner applies it: subscriptions never get a pay action. |
| Blinka | `blinka-hackathon/backend/core/work_queue.py` | A second example of a durable Postgres queue with a fallback poll. |
