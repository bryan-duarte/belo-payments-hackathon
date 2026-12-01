# Demo bills through the rules, Bandeja sections, Simular acción and Ejecutar agente

Bryan asked for four changes on 2026-12-01. Everything stays in Spanish (Chile).

## 1. Demo bills: auto-paid, rejected or waiting

**Scope.** Belo pays only bills that are paid by bank transfer: professional services and
providers that arrive by Gmail or WhatsApp. It does not pay subscriptions, credit cards or
household basic services. The demo bills (Enel, Aguas Andinas, VTR, gastos comunes) become
providers: an English teacher, a psychologist, an accountant, a freelance designer and a lawyer.

**Flow.** A demo bill goes through the real intake (content check, PDF read, calendar item).
Then the demo starts an agent run linked to that item. The run calls `request_payment` from the
Belo CLP account, and the real rules decide with the default policy:

| Amount (CLP) | Rule | Result |
|---|---|---|
| up to 50.000 | P06 auto-approve limit | paid by itself |
| 50.001 to 800.000 | P06 review | waits in Aprobaciones |
| over 800.000 | P04 hard cap | blocked |

The item's own scheduled run is paused, so the bill is never paid twice. When the run's
payment executes, the item becomes paid.

**Onboarding.** When a demo account finishes onboarding (`ONBOARDING_COMPLETED`), five bills
arrive: two paid by themselves, two waiting and one blocked. The auto-paid bills go first.

## 2. Bandeja sections

With "Todos los hilos", the list shows sections in this order: "Te necesita", "Sugerencias",
"En vivo" (runs that you asked for), "Programadas" (runs of the calendar) and "Ofertas y
descuentos" (research runs). `InboxItem` gets `purpose` and `scheduled`.

## 3. Simular acción

The floating "Modo demo" button goes away. In the Bandeja header, where the chat input and
"Enviar" were, demo accounts get "Simular acción": a menu with "Recibir boleta por correo",
"Recibir boleta por WhatsApp" and "Buscar cobros dobles". Each bill shows what the rules will
do with it.

## 4. Ejecutar agente

The first item of the sidebar is "Ejecutar agente". It opens a dialog with the instruction input
and, below it, the capabilities: Gmail, Belo, WhatsApp and historial financiero, each one
connected or with a link to connect it. A started run opens in the Bandeja.
