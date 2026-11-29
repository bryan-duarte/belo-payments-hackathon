# QA hardening, frontend group 5: evidence

Date: 2026-11-29. Branch `fix/qa-g5`.

How the screenshots were taken:

- "After": this worktree's frontend (`next dev --port 3015`) against a second backend from this worktree (`uvicorn --port 8015`, CORS for 3015), both on the dev database. Browser: agent-browser 0.35.1 (headless Chrome), 1440x900 and 375x812.
- "Before": the inbox, thread, Markdown and Belo shots come from this worktree before any edit. The webhooks, memory, rules and history shots come from the unmodified main checkout (ports 3000 and 8000, same database), because the dev server kept serving the edited CSS when I reverted it for the shot.
- Users: `qa04_main` (long inbox run, a memory that is one 276-character word, a webhook whose name is 150 characters; both created through the app API), `qa01_gamma` (agent answers with Markdown), `qa01_delta` (research calendar items).
- Page width check: `document.documentElement.scrollWidth` against `innerWidth` after the page loads.

## BUG-CRIT-004: long text pushes pages sideways

| Page | Width | Before scrollWidth | After scrollWidth |
|---|---|---|---|
| /webhooks | 1440 | 2762 | 1440 |
| /webhooks | 375 | 2454 | 375 |
| /memories | 375 | 1012 | 375 |
| /rules | 375 | 542 | 375 |
| /history | 375 | 376 | 375 |
| /inbox, thread of the 1,805-character run, /calendar, /approvals, /belo | 375 and 1440 | fit already | fit |

Two causes:

1. No global wrap rule. `body` now has `overflow-wrap: anywhere` (`globals.css`), so a long word breaks inside its box and also stops widening flex and table cells. This fixed the webhook name and the memory word. The flex children that hold user text in the inbox list, the thread bubbles and the thread header already had `min-w-0`. With the global rule in place no other page measured wider than the viewport, so I added no more `min-w-0`.
2. A screen-reader-only label (`sr-only` is `position: absolute`) inside a horizontal scroll strip got out of the strip, because the strip was not its containing block. This made the memory table ("Actions" header) widen the page to 683 px. The rules tables did the same at 542 px, and so did the nav count badge ("waiting for you") at 391 px. The scroll containers (console nav strip, memory table, rules tables) now have `relative`. The History header row (chain badge plus "Verify again") now wraps instead of sticking out by 1 px.

Webhook card with a 150-character name:

| Before 1440 | After 1440 |
|---|---|
| ![](before-webhooks-1440.png) | ![](after-webhooks-1440.png) |

| Before 375 | After 375 |
|---|---|
| ![](before-webhooks-375.png) | ![](after-webhooks-375.png) |

Memory, rules and history at 375 (before: the page scrolls sideways; after: only the table scrolls inside its own box):

| Before | After |
|---|---|
| ![](before-memories-375.png) | ![](after-memories-375.png) |
| ![](before-rules-375.png) | ![](after-rules-375.png) |
| ![](before-history-375.png) | ![](after-history-375.png) |

Inbox thread of the 1,805-character run at 375, which fits: ![](after-inbox-long-thread-375.png)

## BUG-MED-004: agent answers showed raw Markdown

New shared component `frontend/src/components/console/AgentText.tsx`:

- `AgentText` renders paragraphs, line breaks, `**bold**`, `*italics*` / `_italics_`, and `-` / `1.` lists as React elements. It never uses `dangerouslySetInnerHTML`, so any HTML in the text shows as plain text.
- `plainPreview` gives one plain line (marks and line breaks removed) for one-line previews.

Where: the run summary and the agent reply bubble in the Inbox run thread, and the findings summary in the thread. Previews use `plainPreview`: the Inbox list subtitle, the History summary column, and the run list in the calendar item panel.

Dependency decision: no Markdown renderer is installed (`package.json` has only next, react, react-dom). I wrote the small renderer instead of adding `react-markdown`. The agent writes only this subset, the renderer is about 100 lines, and it adds no dependency or HTML path.

| Before 1440 (`**` removed, no bold, list run together) | After 1440 |
|---|---|
| ![](before-markdown-thread-1440.png) | ![](after-markdown-thread-1440.png) |

| Before 375 | After 375 | After 375, bullet list |
|---|---|---|
| ![](before-markdown-thread-375.png) | ![](after-markdown-thread-375.png) | ![](after-markdown-list-375.png) |

## BUG-MED-020: no Sign out on phone

`ConsoleShell` now shows a "Sign out" button next to the wordmark below the `md` breakpoint (40 px tall). The desktop account block at the bottom of the side nav is unchanged. Checked at 375: clicking it clears the token and lands on `/login`.

| Before 375 | After 375 |
|---|---|
| ![](before-inbox-375.png) | ![](after-inbox-375.png) |

Same button on another page: ![](after-calendar-375.png)

## BUG-MED-015 (UI): "Run now" started several runs on fast clicks

`ItemPanel.runNow` now checks a `useRef` flag that is set before the request and cleared when it ends, so a second click while the request is pending does nothing. The backend's 409 for a live run already shows in the panel's error box (`actionError` returns the 409 message).

Check: on a research item of `qa01_delta`, I stubbed `fetch` for `POST .../run` so it never returns (no real run started), then clicked "Run now" three times in one tick:

| Code | POST requests sent |
|---|---|
| Before | 3 |
| After | 1 |

## BUG-MED-010 (UI): dates without a year

`dayLabel` (`frontend/src/lib/calendarDates.ts`) adds the year when the day is not in the current year. Check run with Node (`today` = 2026-11-29, locale en-US):

```
dayLabel("2026-12-02") -> "Wed, Dec 2"
dayLabel("2025-01-01") -> "Wed, Jan 1, 2025"
dayLabel("2027-01-01") -> "Fri, Jan 1, 2027"
```

No calendar item in the dev data has a date outside 2026, so there is no screenshot. The item panel has no date input today (planned dates are set by the agent), so there is no `min`/`max` to add. The panel's error box already shows a 422 message from the backend (`actionError` returns 409 and 422 messages).

## BUG-MED-005 (UI): run title

`RunView` has an optional `title?: string | null`. The Inbox run thread header shows `run.title ?? run.instruction` (still shortened by `shortTitle`). The full instruction still shows under the title when it differs. The Inbox list already shows the inbox item's `title`, which the backend builds.

## SEC-MED-002 (UI): ask for Operate only when the user ticks it

The Belo page has an "Also allow Operate (prepare transfers and conversions)" checkbox above "Connect Belo" / "Reconnect Belo", off by default. `api.startBeloConnect(operate)` calls `POST /belo/connect?operate=true` only when it is ticked, and plain `POST /belo/connect` otherwise. Step 2 of "How connecting works" now says to tick Operate before connecting.

Check with `fetch` stubbed (no OAuth started): ticked sent `http://localhost:8015/belo/connect?operate=true`; unticked sent `http://localhost:8015/belo/connect`.

| Before | After, unticked | After, ticked |
|---|---|---|
| ![](before-belo-1440.png) | ![](after-belo-1440-unticked.png) | ![](after-belo-1440-ticked.png) |

## Checks

- `./node_modules/.bin/tsc --noEmit`: pass.
- `./node_modules/.bin/biome check`: pass (100 files, no fixes).
- `./node_modules/.bin/next build`: pass (22 routes, all static).

## CQ-MED-001 (UI): Spanish (Chile) UI

Every user-visible frontend string is now Spanish (Chile) with "tú": landing, sign in, console shell and nav, calendar, inbox and run threads, approvals, rules, memory, history, webhooks, Belo page, empty, loading and error states, aria-labels and sr-only text, page title, description, Open Graph text and the share image (`opengraph-image.png`, `twitter-image.png`). `<html lang="es-CL">` and `og:locale` `es_CL`. The brand name Kalendium stays.

- Dates and numbers use `es-CL` (`03-12-2026, 10:00 a. m.`, `hace 1 h`, `mié, 2 dic`). Money uses `.` for thousands and `,` for decimals; CLP shows whole pesos (`32.450 CLP`).
- API enum values keep their API value and get a Spanish label in the UI: calendar item kinds, statuses and markers, run and operation statuses, inbox statuses, rule effects, verdicts, audit event types, memory kinds and sources, webhook delivery statuses, run limits, and the spend categories in the onboarding summary.
- Demo copy moved from Argentina to Chile: landing preview (Enel, Aguas Andinas, Santander, CLP), footer currencies, inbox and run placeholders, memory placeholder, Belo permission cards. New counterparty limits default to CLP, and the sidebar balance shows CLP first when the account has it.
- The statement upload hides the native file input behind a Spanish "Elegir archivos" button and a "Ningún archivo elegido" / file name line.
- Text that still shows in English comes from the API (run titles, agent summaries, suggestion text, audit summaries, webhook event labels, data the QA users typed). The backend translation lands separately.

Screens below use the existing user `qa04_main` against a backend on port 8016 and the production build on port 3016.

| Page | 1440 px | 375 px |
|---|---|---|
| Landing | ![](es-landing-1440.png) | ![](es-landing-375.png) |
| Sign in | ![](es-login-1440.png) | ![](es-login-375.png) |
| Calendar | ![](es-calendar-1440.png) | ![](es-calendar-375.png) |
| Inbox, run thread open | ![](es-inbox-thread-1440.png) | ![](es-inbox-thread-375.png) |
| Approvals | ![](es-approvals-1440.png) | ![](es-approvals-375.png) |
| Rules | ![](es-rules-1440.png) | ![](es-rules-375.png) |
| Memory | ![](es-memories-1440.png) | ![](es-memories-375.png) |
| History | ![](es-history-1440.png) | ![](es-history-375.png) |
| Webhooks | ![](es-webhooks-1440.png) | ![](es-webhooks-375.png) |
| Belo account | ![](es-belo-1440.png) | ![](es-belo-375.png) |
| Onboarding (finished conversation) | ![](es-onboarding-1440.png) | ![](es-onboarding-375.png) |

Checks: `tsc --noEmit` pass, `biome check` pass (100 files), `next build` pass.
