# Consistent navigation: logo to home, Volver everywhere

## Problem

Bryan asked (2026-11-29) for navigation polish: the logo must always take the user home,
and every place the user drills into must offer an easy way back, in the console too.

## Audit (main at 0277401)

| Page | Logo | Back today | Gap |
| --- | --- | --- | --- |
| Landing `/` | `/` | n/a | Footer wordmark is not a link |
| Login | `/` | logo | none |
| Onboarding | not a link | none (by design) | no way out |
| Gmail callback | not a link | "Volver a la configuración" | logo not a link |
| Console shell | `/calendar` | n/a | no accessible name saying it is home |
| Calendar item panel | | "Volver al calendario" | browser/phone back leaves Calendario instead of closing the item (URL uses replace) |
| Inbox thread drawer | | X only | no Volver; phone back leaves Bandeja; opening a run from Historial or Calendario has no way back to where you came from |
| Cartola detail | | "Cartolas" | opened from Movimientos, back still goes to Cartolas |
| Approvals, rules, memory, history, webhooks, Belo, Movimientos | | top-level pages | none (side nav shows where you are) |
| Unknown URL | | | default Next 404 with no way home |

## Decisions (Bryan, 2026-11-29)

- Console: **Volver + atrás del navegador**. Volver on every detail view, a short trail
  on detail headers, and the browser/phone back closes open panels. No breadcrumb bar on
  top-level pages.
- Onboarding: **Logo al inicio + Salir**. Logo links to the landing page and the header
  has Cerrar sesión. Steps still only move forward (no backend rewind).
- Home for a signed-in user is the console home, Calendario (logo in the console).
  Logged-out pages link the logo to the landing page.

## Changes (frontend only)

1. `lib/navigation.ts`: `withFrom(href, from)` adds a `from` return path; `backTarget(from)`
   validates it (internal path only) and names it ("Volver al historial", ...);
   `useCurrentPath()` returns path + query to pass as `from`.
2. Inbox: opening a thread pushes a history entry (switching threads replaces), closing
   steps back when it was pushed, so the phone back gesture closes the thread. The drawer
   header gets a Volver button (to the origin page when `from` is set, else closes the
   thread). The X stays on desktop.
3. Calendar: opening an item pushes, closing steps back (same rule). Links from the item
   panel to its runs carry `from` so the thread's Volver returns to the same month and item.
4. Historial and Movimientos links carry `from`, so the inbox thread and the cartola detail
   offer "Volver al historial" / "Volver a Movimientos".
5. Cartola detail: header trail `← Cartolas / <cartola>` (or Movimientos when it came from there).
6. Onboarding header: logo links to `/`, Cerrar sesión on the right. Gmail callback logo links
   to `/`. Landing footer wordmark links to `/`. Console logo gets "Ir al inicio (Calendario)".
7. `app/not-found.tsx`: Spanish 404 with logo and "Volver al inicio".

## Done when

- `pnpm lint`, typecheck and build pass.
- Screenshots in `evidence/EVIDENCE.md`: thread drawer with Volver (desktop + phone),
  thread opened from Historial, cartola from Movimientos, onboarding header, 404.

## Implementation notes

## Added scope (Bryan, 2026-11-29): collapse statement lines in the onboarding chat

After a Gmail search the chat printed one line per PDF ("BCI: el PDF tiene clave" x36),
filling the whole view. Now:

8. Backend: every statement progress line also carries structured `data`
   (`event`: found / status / file_failed / password_ok, `bank`, `count` or `status`),
   built in `templates.py` next to the text. No migration (messages already have `data`).
9. Frontend: two or more consecutive statement lines render as one card
   (`StatementProgress.tsx`): headline "36 estados de cuenta · 2 bancos", one row per bank
   with counts (encontrados, leídos, con clave, retenidos, sin poder leer, clave correcta),
   and a "Ver detalle" disclosure that lists each distinct line once with ×N.
   Sessions recorded before this change are read from the fixed template text.

Bryan said to figure out the format, so no decision card for this part.

## Implementation notes

- `us-implementation` / `us-frontend-design` skills are not available in this cloud session;
  followed DESIGN.md (console back link style, Cloud surfaces, no borders on the card,
  Poppins only on headings) and the plan above.
- Opening a thread (inbox) or an item (calendar) from the list pushes a history entry;
  switching between open items replaces it; closing steps back only when this screen pushed
  it, else replaces. Verified with Playwright: open thread → `page.goBack()` →
  URL `/inbox`, drawer gone.
- `from` accepts only same-site paths that start with `/` (not `//`) and a known console
  section; anything else falls back to the default parent.
- Verified: `biome check`, `next build`, backend onboarding tests (+1 assertion on the new
  progress data), full backend suite. Screenshots in `evidence/EVIDENCE.md` use a mocked API
  for inbox, statement and onboarding data (the cloud demo user has no statements or runs).
