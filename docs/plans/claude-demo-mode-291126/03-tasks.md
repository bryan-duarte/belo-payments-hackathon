# Tasks

- [x] T1 `users.is_demo` + migration `f3b8d1c6a2e9` (after `e4a1c9d2b7f3`), `POST /auth/demo`, `AuthConfig.demo_mode`
- [x] T2 Persona and PDF renderer (`modules/demo_mode/persona.py`, `pdfs.py`, `bills.py`)
- [x] T3 `DemoMailbox` + `DemoAwareMailProvider` wired into `GmailService`
- [x] T4 Belo `connect_demo`, `/belo/connect` sends demo users to `/demo/belo`, `POST /demo/belo/authorize`
- [x] T5 WhatsApp: demo accounts activate without Kapso, `POST /demo/whatsapp/connect`, `demo://` media
- [x] T6 `DemoModeService`: bill by Gmail, bill by WhatsApp, advisor scan; `GET /demo/info`, `POST /demo/scenarios`
- [x] T7 Frontend: login demo block, `/demo/gmail`, `/demo/belo`, Simulado labels, WhatsApp one-click, Modo demo panel
- [x] T8 Tests `tests/test_demo_mode.py`
- [x] T9 Backend suite on Bryan's Mac (471 passed), Biome, Next build
- [x] T10 End-to-end run of a demo account and screenshots, `EVIDENCE.md`

## Implementation notes

- `us-planning` / `us-implementation` are not available in this cloud session, so the plan was
  written and executed directly in this format.
- `reportlab` is a new backend dependency (PDF rendering).
- The research agent's Gmail MCP is skipped for demo users (the demo mailbox has no MCP server).
