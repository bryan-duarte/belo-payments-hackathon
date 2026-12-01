# Tasks

- [x] T1 `InboxItem.purpose`, `InboxItem.scheduled` and `InboxItem.payment`
- [x] T2 Provider demo bills with an expected rule result (`modules/demo_mode/bills.py`)
- [x] T3 Demo bill payment: inline intake, no scheduled run for the item, agent run with `request_payment`; the item becomes paid when the payment executes
- [x] T4 Five welcome bills on `ONBOARDING_COMPLETED` for demo accounts
- [x] T5 Bandeja: "Pagos con Belo" first, then sections
- [x] T6 "Simular acción" in the Bandeja header; the floating panel is removed
- [x] T7 "Ejecutar agente" sidebar button and dialog with capabilities
- [x] T8 Tests (495 backend), ruff, Biome
- [x] T9 Fresh demo end to end, screenshots, `EVIDENCE.md`

## Implementation notes

- After the feedback of Bryan (2026-12-01) the Bandeja starts with a "Pagos con Belo" group:
  Por pagar, Pagados, Bloqueados. `InboxItem.payment` comes from the operation of the run, or
  from the Belo order that the run prepared. A run that waits for approval shows once, as the
  approval.
- A simulated bill gets no scheduled run of its own (`upsert_bill(scheduled=False)`), so the
  calendar dispatcher cannot race the demo payment run.
- Each simulated delivery has its own bill number, so a second bill from the same provider is a
  new bill. An item that already had a run is never paid again.
- The Belo history of the persona has the payments of last month to the two auto-paid
  providers, so the new-counterparty risk signal does not hold them.
- import-linter reports one broken contract that already exists on main
  (`modules.memory.service -> modules.guardrails.errors`).
