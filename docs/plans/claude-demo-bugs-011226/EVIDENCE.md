# Evidence: demo-mode bugs of 2026-12-01

Local stack on Bryan's Mac (API :8031, web :3031, `*_demo` databases, real LLM keys). Each run
is a fresh demo account from the login button, then onboarding, the console and the Modo demo
panel (Enel by Gmail, VTR by WhatsApp, the duplicate scan). Playwright at device scale 2,
1280x800 (sidebar pages 1280x1000). "before" is main at 8ea8f36; "after" is this branch. No
password form appeared in either run.

Numbers from the API at the end of each run:

| | before | after |
|---|---|---|
| Calendar entries for Pagar Enel | 3 (run and pay day on Dec 1, due Dec 13) | 1 (due Dec 13) |
| Calendar entries for Pagar VTR | 3 | 1 (due Dec 18) |
| Calendar entries for the BCI card | 3 | 1 (due Dec 11) |
| Bandeja "Requiere tu aprobación" | 1 (a suggestion) | 0 |
| Suggestions from the scan | Netflix 15,99 USD twice, 3 subscriptions 30,97 USD, Enel 38.500, Arriendo 680.000, QPX 189 USD | NETFLIX.COM twice, XSOLLA 189.990 CLP not recognised, Spotify 6.490 to 7.490 CLP, ChatGPT 20,00 USD a month |
| Belo MCP offered after WhatsApp connect | no | yes |

## 1. One calendar entry per payable

![Before: three entries per payable](evidence/before-11-calendar.png)
![After: one entry per payable, on its due date](evidence/after-11-calendar.png)
![After: full month](evidence/after-11b-calendar-full.png)

## 2. Approvals

![Before: Bandeja says 1 needs approval](evidence/before-13-bandeja.png)
![After: Bandeja approval count 0](evidence/after-13-bandeja.png)
![Aprobaciones, before](evidence/before-12-aprobaciones.png)
![Aprobaciones, after](evidence/after-12-aprobaciones.png)

## 3. Cuenta Belo in demo mode

![Before: real-login copy and troubleshooting](evidence/before-08-cuenta-belo.png)
![After: Simulado badge and demo copy (connected state)](evidence/after-08-cuenta-belo.png)

## 4. Suggestions consistent with the persona

![Before: scan result](evidence/before-10-scan-result.png)
![After: scan result](evidence/after-10-scan-result.png)

## 5. Small issues

(a) Onboarding calendar summary: no past charges, readable dates.

![Before](evidence/before-02-plan-summary.png)
![After](evidence/after-02-plan-summary.png)

(b) Sidebar user chip.

![Before: badge wraps, avatar JU](evidence/before-05-sidebar-user-chip.png)
![After: badge on one line, avatar CR](evidence/after-05-sidebar-user-chip.png)
![After: whole sidebar](evidence/after-05b-sidebar.png)

(c) Greeting presents Kalendium.

![Before](evidence/before-01-onboarding-greeting.png)
![After](evidence/after-01-onboarding-greeting.png)

(d) Connecting WhatsApp keeps the Belo block.

![Before: onboarding ends at once](evidence/before-03-after-whatsapp-connect.png)
![After: Belo block and Terminar](evidence/after-03-after-whatsapp-connect.png)
![After: finished with both connected](evidence/after-04-onboarding-finished.png)

## 6. Extractos

![Before: Cartolas page](evidence/before-06-extractos.png)
![After: Extractos page and new description](evidence/after-06-extractos.png)
![Before: Movimientos tabs](evidence/before-07-movimientos-tabs.png)
![After: Movimientos tabs](evidence/after-07-movimientos-tabs.png)

## Demo panel

![Before](evidence/before-09-demo-panel-result.png)
![After](evidence/after-09-demo-panel-result.png)

## Bug 2, option A (Bryan, 2026-12-01): Aprobaciones lists the orders ready to pay

Same demo account as the "after" run above. Before = main 027feb1; after = this change.
Calendar strip "3 cosas te necesitan"; Aprobaciones "3 pagos te esperan" with 3 order cards
(Abrir Belo, Marcar como pagada). Bandeja "Requiere tu aprobación" stays at real approvals only.

![Before: Aprobaciones says 0 while the calendar says 3](evidence/before-14-aprobaciones.png)
![After: Aprobaciones lists the 3 orders ready to pay in Belo](evidence/after-14-aprobaciones.png)
![After: Aprobaciones on a phone](evidence/after-14b-aprobaciones-phone.png)
![Before: calendar strip, 3 things need you](evidence/before-15-calendar-strip.png)
![After: calendar strip, unchanged at 3, now matching Aprobaciones](evidence/after-15-calendar-strip.png)
