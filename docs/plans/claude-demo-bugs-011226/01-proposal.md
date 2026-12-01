# Demo-mode bugs found on production (2026-12-01)

A fresh demo account at kalendium.bryanjavier.com showed five groups of bugs. Bryan also asked
to rename "Cartolas" to "Extractos". Each bug below has its root cause and the fix.

## 1. Each payable shows up three times in the calendar

**Root cause.** Nothing is created twice. `modules/calendar/projection.py` turns one payable
item (bill or card statement) into three entries: its past agent run ("run"), its pay day
("planned") and its due date ("due"). The demo bills are due within the pay buffer, so the pay
day is today and the agent runs today: two "Pagar ..." entries on today plus the due date.
Once the order is ready, every entry of the item is painted "Te necesita".

**Fix.** A payable item projects at most two entries: the pay day only while the pay run is
still ahead (scheduled, running, paused, and not on the due date itself), and the due date.
Its runs stay in the item panel and the inbox. After the run the item is one entry, on its
due date. Test: `tests/test_calendar_projection.py`.

## 2. Approvals count mismatch

**Root cause.** Three things used approval words:

- Aprobaciones lists only payment operations that a rule held (`pending_approval`).
- Bandeja "Requiere tu aprobación" counted those plus every HIGH suggestion.
- Calendar "Te necesita" counts items whose Belo order is ready to pay or failed.

**Fix.** A suggestion is advice, so the advisor no longer marks it "needs you": Bandeja "Requiere tu aprobación" counts only real approvals. Bryan chose option A: Aprobaciones
also lists the Belo orders ready to pay (`GET /calendar/ready-orders`), with "Abrir Belo" and
"Marcar como pagada", and its header counts both. Demo: calendar 3, Aprobaciones 3.

## 3. Cuenta Belo page in demo mode

**Root cause.** `BeloAccountView` has no demo branch: real-login steps, troubleshooting and
the "Pídele al equipo de Belo" note show for demo users. The illustration is lazy-loaded; on
production it was never requested (`complete=false`, no network request), so it showed as a
broken image.

**Fix.** Demo users see the Simulado badge, demo steps and copy, and no troubleshooting. The
illustration loads eagerly.

## 4. Suggestions mix the generic simulated Belo bank with the persona

**Root cause.** Demo-mode accounts were seeded with `DEMO_HISTORY`, the Belo history made for
the @nickname judge accounts (Netflix/Spotify/iCloud in USD, Enel 38.500, QPX*DIGITAL SVCS).
The advisor merges it with the persona's statements. The persona's own signals were missed:
XSOLLA fell outside the 7-day "new merchant" window because a card statement row is only known
after its period closes; no detector looked at price changes or foreign-currency charges; and
the 60-day scan window holds too few months for a price change.

**Fix.**

- Demo-mode accounts get `PERSONA_HISTORY`: top-ups from Banco Falabella, transfers to
  Francisca Rojas, a USD purchase and yield. Nothing that contradicts the statements.
- "New merchant" on a statement account is measured from that account's latest row.
- New detector `price_increase`: a fixed monthly charge that now costs more (Spotify
  6.490 to 7.490).
- New detector `foreign_currency_charge`: a monthly charge in another currency than the rest
  of the card (ChatGPT 20 USD on the BCI card).
- The scan reads 200 days of history for the detectors that compare months; the other
  detectors keep the configured window.

Test: `tests/test_demo_persona_signals.py` (three dates across the statement cycle).

## 5. Small issues

- (a) The planner stored a subscription's last expected charge even when it was already past.
  It now rolls it forward to the next charge on or after today, and the onboarding summary
  lists the soonest items with readable dates.
- (b) The Simulado badge never wraps; the avatar uses the display name ("CR").
- (c) The welcome fallback template said "Soy tu asistente de Belo"; it now says Kalendium.
- (d) Connecting WhatsApp no longer ends onboarding. The step ends by itself when WhatsApp and
  Belo are both connected; otherwise a "Terminar" button ends it.

## 6. Cartolas becomes Extractos

Every UI string, the page description ("Los extractos que encontramos en tu Gmail...") and the
Movimientos tab. Routes and code identifiers stay the same.
