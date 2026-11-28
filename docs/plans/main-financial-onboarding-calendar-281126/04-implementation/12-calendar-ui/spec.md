# Calendar UI and run thread cards

| | |
|---|---|
| **What changes** | `/calendar` becomes the home page. It shows a month grid and an agenda of research actions, bills, card statements, subscriptions and offers. Each run opens its inbox thread. Bill threads show a Belo order card with "Open Belo" and "Mark as paid". |
| **Who notices** | Every user, on every login. |
| **Files** | 10 new · 7 edited · 0 deleted |
| **Depends on** | [Calendar](../06-calendar/spec.md), [Scheduled agents](../07-agent-tasks/spec.md), [Onboarding UI](../11-onboarding-ui/spec.md) |

## Today → Proposed

**Today.** `/` and the login open `/inbox`. A run thread shows tool steps and a payment approval card only.

**Proposed.** `/` and the login open `/calendar`. The calendar is the board of what the agent does for the user. A run thread renders two new event cards: the findings of a research run and the Belo order of a bill run.

## Files

| File | Change | +/− | What happens |
|---|---|---|---|
| `frontend/src/app/(console)/calendar/page.tsx` | `NEW` | `~+20` | `<Suspense>` + `CalendarScreen`, `data-wide`. |
| `frontend/src/components/calendar/CalendarScreen.tsx` | `NEW` | `~+140` | Month state in `?month=`, item state in `?item=`, data load, layout. |
| `frontend/src/components/calendar/MonthGrid.tsx` | `NEW` | `~+110` | 6×7 grid, up to 3 entries per day, "+N more". |
| `frontend/src/components/calendar/Agenda.tsx` | `NEW` | `~+80` | Entries grouped by day from today. |
| `frontend/src/components/calendar/ItemPanel.tsx` | `NEW` | `~+160` | Item detail, frequency edit, pause, run now, run history, order card, mark paid. |
| `frontend/src/components/calendar/EntryChip.tsx` | `NEW` | `~+50` | One entry: kind mark, title, amount, status in words. |
| `frontend/src/components/runs/BeloOrderCard.tsx` | `NEW` | `~+80` | Payee, amount, reference, pay-by, checks, "Open Belo", "Mark as paid". |
| `frontend/src/components/runs/FindingsList.tsx` | `NEW` | `~+60` | Offers with source link, requirement and validity. |
| `frontend/src/lib/calendarDates.ts` | `NEW` | `+36` | `monthMatrix`, `isoDay`, `addMonths`, `monthLabel`. |
| `frontend/src/lib/calendarTypes.ts` | `NEW` | `~+60` | Mirrors `contracts/calendar.py`. |
| `frontend/src/lib/api.ts` | `EDIT` | `~+25 −0` | Calendar calls. |
| `frontend/src/lib/types.ts` | `EDIT` | `~+8 −0` | New run event types, `purpose` and `calendar_item_id` on runs, `notice` inbox kind. |
| `frontend/src/components/inbox/ThreadEntries.tsx` | `EDIT` | `~+30 −2` | Map `findings_recorded` and `belo_order_prepared` to entries. Add tool labels. |
| `frontend/src/components/inbox/InboxScreen.tsx` | `EDIT` | `~+6 −1` | Route `notice` items to their link. |
| `frontend/src/components/console/ConsoleShell.tsx` | `EDIT` | `+2 −0` | Calendar first in the nav. Setup link. Logo to `/calendar`. |
| `frontend/next.config.ts` | `EDIT` | `+1 −1` | Redirect `/` to `/calendar`. |
| `frontend/src/components/console/styles.ts` | `EDIT` | `~+4 −0` | Calendar cell and chip classes. |

## What the user sees

```text
/calendar                                                    (home)
┌───────────┬──────────────────────────────────────────────┬──────────────────────────┐
│ Calendar  │  December 2026            ‹ Today ›          │ Card statement · BCI     │
│ Inbox     ├──────┬──────┬──────┬──────┬──────┬──────┬────┤ Due 5 Dec · 412,300 CLP │
│ Runs      │ Mon  │ Tue  │ Wed  │ Thu  │ Fri  │ Sat  │ Sun│ Planned 25 Nov (payday) │
│ Approvals │      │  1   │  2   │  3   │  4   │  5   │  6 │                          │
│ Rules     │      │◇McDo │      │●Netf │      │!BCI  │    │ Belo order ready         │
│ History   │      │      │      │ lix  │      │ due  │    │ 412,300 CLP to BCI       │
│ Memory    ├──────┼──────┼──────┼──────┼──────┼──────┼────┤ ( Open Belo )            │
│ Webhooks  │  7   │  8   │  9   │ 10   │ 11   │ 12   │ 13 │ Mark as paid             │
│ Belo acct │      │◇McDo │★2x1  │      │      │      │    │                          │
│ Setup     │      │      │ BCI  │      │      │      │    │ Runs                     │
│           │ ...                                          │ 25 Nov  Order prepared › │
└───────────┴──────────────────────────────────────────────┴──────────────────────────┘
◇ research   ● subscription (info)   ! bill or card statement   ★ offer
```

## Steps

### Unit 1 — `feat(calendar-ui): show the calendar board as the home page`

- [ ] **1. Add the API calls and the types.** `api.calendar(start, end)`, `api.calendarItem(id)`, `api.updateCalendarItem(id, change)`, `api.markPaid(id)`, `api.runCalendarItem(id)`.
    - *Done when* `pnpm check` passes.
- [ ] **2. Write the date helpers.** Use `Intl.DateTimeFormat` with the browser locale. Weeks start on Monday.
    - *Done when* `monthMatrix(2026, 11)` returns 6 rows that start on Monday 30 November 2026.
- [ ] **3. Write the grid, the agenda and the chips.** Every state is a word ("Paid", "Ready to pay", "Scheduled"), never a color alone. Use `belo` only for "Needs you" items (`awaiting_payment`, `failed`).
    - *Done when* a month with 12 entries renders, and a day with 5 entries shows 3 chips and "+2 more".
- [ ] **4. Make it the home page.** Put Calendar first in `NAV_ITEMS`. Add a "Setup" link to `/onboarding`. Point the logo and the `/` redirect to `/calendar`.
    - *Done when* a login lands on `/calendar`.

### Unit 2 — `feat(calendar-ui): open items, edit schedules and mark bills paid`

- [ ] **5. Write `ItemPanel`.** Show the kind, the dates, the amount and the run history. Each run links to `/inbox?item={run_id}`. A research item has a frequency select (7, 14, 30 days), "Pause" and "Run now". A bill or card statement with an order shows the order card.
    - *Done when* "Run now" on a research item opens a new thread in the inbox.
- [ ] **6. Write `BeloOrderCard`.** "Open Belo" opens `order.console_url` in a new tab with `rel="noopener noreferrer"`. "Mark as paid" calls `api.markPaid` and shows the "Paid" state.
    - *Done when* the item turns "Paid" on the grid after the click.

> [!WARNING]
> Label "Mark as paid" as the user's statement, not as a payment. The app moves no money. The user pays in Belo.

### Unit 3 — `feat(inbox): render research findings and belo orders in run threads`

- [ ] **7. Map the new run events.** `findings_recorded` becomes a `findings` entry. `belo_order_prepared` becomes an `order` entry. Add labels for `get_financial_profile`, `record_findings`, `get_bill`, `check_bill`, `prepare_belo_order`, `tavily_search`, `tavily_extract` and `GMAIL_FETCH_EMAILS`.
    - *Done when* a research thread shows its offers with source links, and a bill thread shows the order card.
- [ ] **8. Route the notices.** An inbox `notice` item opens its `link` (for example `/onboarding` for a locked statement).
    - *Done when* a flagged mail notice opens and explains why the agent did not read it.

## Changes

> [!NOTE]
> Snippets are orientative.

### `frontend/next.config.ts`

```diff
--- a/frontend/next.config.ts
+++ b/frontend/next.config.ts
@@ -7,3 +7,3 @@ const nextConfig: NextConfig = {
   redirects: async () => [
-    { source: "/", destination: "/inbox", permanent: false },
+    { source: "/", destination: "/calendar", permanent: false },
   ],
```

### `frontend/src/components/console/ConsoleShell.tsx`

```diff
--- a/frontend/src/components/console/ConsoleShell.tsx
+++ b/frontend/src/components/console/ConsoleShell.tsx
@@ -10,10 +10,12 @@
 const NAV_ITEMS = [
+  { href: "/calendar", label: "Calendar" },
   { href: "/inbox", label: "Inbox" },
   { href: "/runs", label: "Runs" },
   { href: "/approvals", label: "Approvals" },
   { href: "/rules", label: "Rules" },
   { href: "/history", label: "History" },
   { href: "/memories", label: "Memory" },
   { href: "/webhooks", label: "Webhooks" },
   { href: "/belo", label: "Belo account" },
+  { href: "/onboarding", label: "Setup" },
 ];
```

> [!NOTE]
> Also change the logo `href` from `/inbox` to `/calendar` in the same file. `HOME_PATH` in `login/page.tsx` changes in [Onboarding UI](../11-onboarding-ui/spec.md).

### `frontend/src/lib/calendarDates.ts` (new)

```diff
--- /dev/null
+++ b/frontend/src/lib/calendarDates.ts
@@ -0,0 +1,36 @@
+const DAYS_PER_WEEK = 7;
+const GRID_WEEKS = 6;
+
+/** Local calendar day as YYYY-MM-DD, never through toISOString (that shifts to UTC). */
+export function isoDay(date: Date): string {
+  const month = String(date.getMonth() + 1).padStart(2, "0");
+  const day = String(date.getDate()).padStart(2, "0");
+  return `${date.getFullYear()}-${month}-${day}`;
+}
+
+export function addMonths(year: number, monthIndex: number, delta: number): [number, number] {
+  const moved = new Date(year, monthIndex + delta, 1);
+  return [moved.getFullYear(), moved.getMonth()];
+}
+
+/** Six Monday-first weeks that cover the month. */
+export function monthMatrix(year: number, monthIndex: number): Date[][] {
+  const first = new Date(year, monthIndex, 1);
+  const mondayOffset = (first.getDay() + 6) % DAYS_PER_WEEK;
+  const start = new Date(year, monthIndex, 1 - mondayOffset);
+  return Array.from({ length: GRID_WEEKS }, (_, week) =>
+    Array.from(
+      { length: DAYS_PER_WEEK },
+      (_, weekday) =>
+        new Date(start.getFullYear(), start.getMonth(), start.getDate() + week * DAYS_PER_WEEK + weekday),
+    ),
+  );
+}
+
+export function monthLabel(year: number, monthIndex: number, locale?: string): string {
+  return new Intl.DateTimeFormat(locale, { month: "long", year: "numeric" }).format(
+    new Date(year, monthIndex, 1),
+  );
+}
+
+export const isSameDay = (left: Date, right: Date) => isoDay(left) === isoDay(right);
```

## Contracts

```ts
// lib/calendarTypes.ts (mirror of contracts/calendar.py)
export type CalendarItemKind = "research" | "bill" | "card_statement" | "subscription" | "offer";
export type CalendarItemStatus = "scheduled" | "running" | "awaiting_payment" | "paid" | "done" | "paused" | "cancelled" | "failed";
export type CalendarEntry = { item_id: string; kind: CalendarItemKind; on: string;
  marker: "run" | "planned" | "due" | "charge" | "offer"; title: string; amount: Money | null;
  status: CalendarItemStatus; run_id: string | null; is_projection: boolean };
export type BeloOrder = { payee: string; amount: Money; reference: string | null; pay_by: string;
  console_url: string; notes: string[]; prepared_by_run: string; prepared_at: string };
export type Offer = { title: string; source_url: string; requires: string | null; discount: string | null;
  valid_on: string | null; valid_until: string | null };
```

## References

| Source | Path | Use it for |
|---|---|---|
| This repo | `frontend/src/components/inbox/InboxScreen.tsx` | The URL state (`?item=`) and the two-pane grid. Use the same for `?month=` and `?item=`. |
| This repo | `frontend/src/components/runs/OperationCard.tsx`, `frontend/src/components/approvals/PendingOperation.tsx` | The card style for `BeloOrderCard`. |
| This repo | `frontend/src/components/inbox/ThreadEntries.tsx` (`threadEntries`, `TOOL_LABELS`) | Where the new entry kinds go. |
| Blinka | `blinka-hackathon/frontend/src/components/bills/DecisionCard.tsx`, `RuleComparison.tsx` | The check rows (pass, warn, fail) in words for the order card. |
| Blinka | `blinka-hackathon/frontend/src/components/inbox/AgentActivity.tsx` | A compact tool timeline for research runs. |
| This repo | `frontend/DESIGN.md` | No shadows, no second accent, pills and `rounded-lg` only, states in words. |
