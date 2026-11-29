# Evidence: consistent navigation + onboarding statement summary

Captured with Playwright against `next start` (port 3100) and the local API (port 8100).
Inbox items, the statement detail, the audit record and the onboarding conversation are
mocked fixtures; the shell, nav and everything else are the real app.

## Inbox thread: Volver, and the browser back closes it

Opening a thread adds a history entry, so the back button or the phone's back gesture closes
the thread instead of leaving Bandeja (checked: `goBack()` lands on `/inbox` with no drawer).

![Thread with Volver on desktop](01-inbox-thread-volver-desktop.png)

On phones the thread is full screen; Volver replaces the X.

![Thread with Volver on phone](02-inbox-thread-volver-phone.png)

## Thread opened from Historial returns to Historial

![Thread opened from Historial](03-thread-from-history.png)

## Cartola detail: trail back to where you came from

From Movimientos:

![Cartola opened from Movimientos](04-cartola-from-movimientos.png)

From Cartolas:

![Cartola opened from Cartolas](05-cartola-from-cartolas.png)

## Onboarding: logo goes home, Cerrar sesión, statements summarized per bank

36 "el PDF tiene clave" lines become one card with per-bank counts.

![Onboarding with the statement summary](06-onboarding-statements-summary.png)

![Detail opened: each distinct line once with its count](07-onboarding-statements-detail-open.png)

![Onboarding on phone](08-onboarding-phone.png)

## Unknown URL

![404 with a way home](09-not-found.png)
