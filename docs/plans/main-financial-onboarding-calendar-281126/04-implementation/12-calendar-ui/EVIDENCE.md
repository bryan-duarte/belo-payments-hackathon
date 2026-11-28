# Calendar UI: screenshot evidence

Local run on 2026-11-28. Backend on port 8012 and frontend on port 3012, with a fresh product
DB (`belo_product_cal12`) and agent DB (`belo_agent_cal12`) migrated to head. A seed script put
demo items and runs on the calendar of the test user `valentina`. The viewport is 1440x960
(desktop) and 390x844 (phone), at 2x.

## 1. A login lands on `/calendar`

The nickname login opens the calendar. Calendar is first in the nav, and "Setup" is last.

![Login lands on calendar](evidence/01-login-lands-on-calendar.png)

## 2. Month grid and agenda

December 2026. Weeks start on Monday 30 November. Every chip shows its state as a word. Only the
card statement that is "Ready to pay" uses the Belo accent ("Needs you").

![December grid](evidence/02-december-grid.png)

## 3. A day with more entries than fit

15 December has 6 entries: the grid shows 3 chips and "+3 more". The click shows that day in the
side panel.

![Day with more entries](evidence/03-day-with-more-entries.png)

## 4. Card statement with its Belo order

The item panel shows the dates, the amount, the order card ("Open Belo", "Mark as paid") and the
run history. "Open Belo" opens `console_url` in a new tab with `rel="noopener noreferrer"`. The
copy under the buttons says that the app moves no money.

![Card statement order](evidence/04-card-statement-order.png)

## 5. After "Mark as paid"

The order card and the grid chip on 5 December both show "Paid".

![Marked paid](evidence/05-marked-paid.png)

## 6. Research item: frequency, pause, run now, full run history

The run history comes from the new `GET /calendar/items/{id}/runs` endpoint, newest first. Each
run links to `/inbox?item={run_id}`. Past runs show "Ran" on the grid.

![Research item](evidence/06-research-item-history.png)

## 7. Research run thread with findings

`findings_recorded` renders the offers with discount, requirement, validity and source link. The
tool steps use the new labels ("Read your financial profile", "Searched the web", "Saved the
offers it found").

![Research thread](evidence/07-research-thread-findings.png)

## 8. Bill run thread with the order card

`belo_order_prepared` renders the order card with the checks in words ("Pass", "Look first").
The card reads the item, so it shows "Paid" after step 5.

![Bill thread](evidence/08-bill-thread-order-card.png)

## 9. "Run now" opens a new inbox thread

"Run now" on "Find promos for Cinemark" starts a run and opens its thread. The run fails here
because the Anthropic key in the local `.env` is not valid. That is outside this change.

![Run now](evidence/09-run-now-opens-thread.png)

## 10. Phone width

Below the `md` breakpoint the grid is hidden and the agenda is the calendar.

![Mobile agenda](evidence/10-mobile-agenda.png)
