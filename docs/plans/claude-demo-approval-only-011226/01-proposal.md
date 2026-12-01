# The agent never pays: transfer requests, any bank in the demo

Bryan asked for these changes on 2026-12-01, before the hackathon demo day.

## 1. The agent only requests transfers

Through Belo, the agent can only create a transfer request. Money moves only when the user
approves it. So:

- `PaymentsService`: when the rules pass a request from the agent, it does not execute. It
  waits in `pending_approval` with "Solicitud lista para tu aprobación: ... cumple tus N reglas.
  Belo transfiere solo cuando la apruebes." A request that a rule flags waits too ("Revisa antes
  de aprobar..."). A blocked request stays blocked. Only a human approval executes.
- A bill becomes paid when its transfer executes after the approval
  (`AgentService.settle_item_after_transfer`, subscribed to `operation.executed`).
- Wording: Bandeja group "Transferencias con Belo" (Por aprobar, Transferidas, Bloqueadas);
  status tag "Transferida"; demo bill hints "Cumple tus reglas", "Supera tu límite", "Se
  bloquea"; rules table "Sin revisión extra hasta" and "Nunca transferir más de"; the agent's
  tool and prompt say it never pays.

## 2. Card statements are reminders

Belo cannot pay a credit card. A card statement item has no agent run (`next_run_at` is
empty) and `run_now` refuses it. The user can still mark it paid.

## 3. Any bank in the demo

A demo account always gets the persona's banks, Banco Falabella first and BCI second, whatever
it picks in the bank step. The demo Gmail card no longer names the banks.

## 4. Bandeja controls

"Ejecutar agente" moves from the sidebar into the Bandeja header. "Simular acción" drops the
dot (it looked like a recording) and gets a sparkle icon, as a secondary button.

## 5. Production issues from the last check

- The sidebar Belo balance refreshes when the user changes section.
- The Gmail notice no longer says "la está pagando".
- The repeated Alma bill with risk 0: every request now waits for the user, so a repeated
  bill can never move money by itself. The velocity signal still fires from 3 transfers in
  24 hours.
