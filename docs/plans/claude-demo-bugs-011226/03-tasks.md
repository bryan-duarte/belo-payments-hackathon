# Tasks

- [x] T1 Projection: one entry per payable after its pay run (`modules/calendar/projection.py`), test `tests/test_calendar_projection.py`
- [x] T2 Approvals: a suggestion never counts as "needs you" (advisor); option A: `GET /calendar/ready-orders` and a "Listos para pagar en Belo" section in Aprobaciones whose header counts both; test `test_ready_orders_lists_only_payables_waiting_to_be_paid_in_belo`
- [x] T3 Cuenta Belo: Simulado badge, demo steps and copy, no troubleshooting for demo users, eager illustration
- [x] T4 Persona Belo history (`scripts/demo_history.py` `PERSONA_HISTORY`, `seed_persona_bank_for`), wired for demo-mode accounts only
- [x] T5 Advisor: statement-aware "new merchant" window, `price_increase` and `foreign_currency_charge` detectors, 200-day history; test `tests/test_demo_persona_signals.py`
- [x] T6 Planner rolls past subscription charges forward; onboarding summary lists the soonest items with readable dates
- [x] T7 Sidebar chip: badge on one line, initials from the display name
- [x] T8 Welcome fallback presents Kalendium
- [x] T9 Last onboarding step keeps the Belo block until both are handled ("Terminar")
- [x] T10 Cartolas becomes Extractos, new page description
- [x] T11 Backend suite, ruff, Biome, Next build
- [x] T12 Fresh demo end to end, before and after screenshots, `EVIDENCE.md`

## Implementation notes

- `us-planning` and `us-implementation` are not installed on this Mac, so the plan was written
  and executed directly in this format, as in `claude-demo-mode-291126`.
- import-linter reports one broken contract that already exists on main:
  `modules.memory.service -> modules.guardrails.errors`. This change does not touch it.
