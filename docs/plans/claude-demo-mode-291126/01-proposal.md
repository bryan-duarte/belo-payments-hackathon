# Demo mode for the hackathon judges

## Problem

Judges will not connect their real Gmail, WhatsApp or Belo account to an MVP, and they do not
have bank statements to upload. Without those connections onboarding finds nothing, so the
memories, ledger, calendar, agent actions and inbox outcomes never appear.

## Proposal

1. **Entry.** The login shows "Probar con datos de demostración". One click creates a fresh,
   isolated account (`users.is_demo = true`, email `juez-xxxx@demo.kalendium.app`), seeds its
   simulated Belo bank and opens onboarding. `BELO_DEMO__MODE_ENABLED` (default true) hides it.
2. **Persona.** `backend/modules/demo_mode/persona.py` builds an invented customer, Camila Rojas,
   with the last six closed periods of three products, relative to today: BCI Visa (locked PDF,
   password shown in the email), CMR Falabella card and a Banco Falabella checking-account cartola.
   18 PDFs rendered with reportlab, with subscriptions, utilities, installments, salary, rent,
   a Spotify price hike, a USD subscription, a duplicate Netflix charge and a suspicious charge.
3. **Gmail (simulated).** `DemoAwareMailProvider` wraps the Composio provider. Demo users get
   `DemoMailbox`, which answers the same Composio tools: search returns the persona's statement
   emails, attachments are rendered on the fly. Connect goes to `/demo/gmail`, a simulated
   permission screen, then the normal callback. The real pipeline (classification, password,
   extraction, memories, calendar) runs unchanged.
4. **WhatsApp (simulated).** In a demo account "Conectar WhatsApp simulado" links a fictitious
   `+5690xxxxxxx` number with no Kapso call and no code. Demo bills arrive as WhatsApp documents
   whose media is `demo://...`.
5. **Belo MCP (simulated).** "Conectar Belo" sends demo users to `/demo/belo`, a simulated
   authorization screen; it saves a connection with issuer `demo://belo` and never calls Belo.
   Payments already run on the simulated Belo bank.
6. **Modo demo panel.** A floating panel in the console (demo accounts only): pick one of four
   bills (Enel, Aguas Andinas, VTR, gastos comunes) and make it arrive by Gmail or WhatsApp
   (real bill intake, agent, calendar and approvals), or scan the history for duplicate and
   suspicious charges (real advisor). It also shows the BCI PDF password and the demo email.
7. Every simulated connection carries a "Simulado" label.

Real accounts keep the real providers: routing is by `is_demo` and by `demo_` connected-account
ids, so nothing changes for them.
