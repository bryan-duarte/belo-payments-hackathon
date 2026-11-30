# Evidence: demo mode for the judges

Isolated stack of this branch on Bryan's Mac (API :8031, web :3031, own `*_demo` databases),
real LLM keys, a fresh demo account created from the login button. Every connection is
simulated; the extraction, memories, calendar, agent and advisor ran for real. Playwright at
device scale 2, desktop 1280x800 and phone 390x844. The round "N" button is the Next.js dev
indicator (dev only).

Onboarding took 1.3 minutes from the demo button to "¡Todo listo!": 18 statements found,
328 statement movements, 77 facts, 19 calendar events. Backend suite: 471 passed.

## Entry

![Login with the demo block, desktop](evidence/01-login-demo-desktop.png)
![Login with the demo block, phone](evidence/02-login-demo-phone.png)

## No password in demo mode (2026-11-30 fix)

Demo statement PDFs are never locked, so onboarding reads them all without a password form (BCI 6/6, Falabella 12/12; onboarding 0.8 min, 472 tests passed).

![Onboarding reads every statement with no password form](evidence/30-onboarding-no-password.png)
![Analysis summary, no password step](evidence/31-analysis-summary-no-password.png)
![Modo demo panel without a password row](evidence/32-demo-panel-no-password.png)

## Onboarding with simulated connections

![Gmail card marked Simulado](evidence/03-onboarding-gmail-simulado.png)
![Simulated Gmail permission page](evidence/04-gmail-simulated-permission.png)
![Analysis summary](evidence/06-analysis-summary.png)
![Plan summary](evidence/07-plan-summary.png)
![WhatsApp step: one-click simulated connect](evidence/08-whatsapp-step-demo.png)
![WhatsApp connected with a fictitious number](evidence/09-whatsapp-connected-simulado.png)
![End of onboarding](evidence/09b-onboarding-finished.png)
![Belo MCP block marked Simulado](evidence/10a-belo-mcp-block.png)
![Simulated Belo authorization page](evidence/10b-belo-simulated-permission.png)
![Belo connected](evidence/10c-belo-connected.png)

## Console fed by the demo data

![Calendar](evidence/11-calendar.png)
![Memoria: 101 memories](evidence/12-memories.png)
![Movimientos: 375 rows](evidence/13-movimientos.png)
![Cartolas: BCI 6, Banco Falabella 12](evidence/14-cartolas.png)

## Modo demo panel

![Panel, desktop](evidence/15-demo-panel-desktop.png)
![Panel, phone](evidence/16-demo-panel-phone.png)
![Enel bill by WhatsApp](evidence/17-enel-por-whatsapp-result.png)
![VTR bill by Gmail](evidence/17b-vtr-por-gmail-result.png)
![Scan: 7 new suggestions](evidence/18-advisor-scan-result.png)
![Calendar with Pagar Enel and Pagar VTR](evidence/19-calendar-new-bills.png)
![Bandeja with the payment orders and the duplicate Netflix and unknown charge findings](evidence/20-bandeja.png)
![Aprobaciones](evidence/21-aprobaciones.png)

## Seen during the run, outside this change

These come from the calendar, inbox and memory features, not from demo mode; listed for follow-up.

1. Duplicate "Pagar ..." tasks on today's list (Enel, VTR, BCI card), and the payment tasks are
   dated today instead of before their due dates.
2. Calendar side panel shows "Por pagar $0" while three payments are "Listo para pagar".
3. Bandeja shows "Requiere tu aprobación 2" while Aprobaciones is empty.
4. Some inbox texts use other amounts or currencies than the data (Enel $38.500, subscriptions in USD).
5. "Aprendí 77 cosas" in onboarding vs 101 memories in Memoria.
6. The plan summary lists two past events and a raw merchant name ("Apple Bill Icloud").
7. The sidebar Belo card is cut at 800 px height.

Fixed in this branch after the run: the narrator introduced itself as "Belo" (now Kalendium),
and the floating Modo demo button covered the last rows of pages (the console now leaves room).
