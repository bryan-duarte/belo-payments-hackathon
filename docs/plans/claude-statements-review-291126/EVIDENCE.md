# Evidence: Movimientos and Cartolas

These screenshots come from the built console (`next build` + `next start`) against the local API on this branch. The demo user has 6 BCI statements (some from Gmail, some uploaded, 124 rows) and 4 Belo account rows, all stored in the `user_transactions` ledger. The data is seeded and synthetic. The end-to-end run with Bryan's 12 real BCI statements is added in a follow-up.

## Movimientos (`/transactions`): every source, each row shows its origin

Totals cover every match. The chips filter by source (Cartolas 124, Belo 4), and each statement row links to its cartola.

![Movimientos, desktop](evidence/01-desktop-transactions.png)
![Movimientos, phone](evidence/02-phone-transactions.png)

## Cartolas (`/statements`): the statements behind the memories

![Cartolas, desktop](evidence/03-desktop-statements.png)
![Cartolas, phone](evidence/04-phone-statements.png)

## Statement detail (`/statements?id=…`): header, "Abrir PDF", and the rows read from it

"Abrir PDF" fetches `GET /statements/{id}/pdf`, which opens the PDF with the user's saved bank password.

![Statement detail, desktop](evidence/05-desktop-detail.png)
![Statement detail, phone](evidence/06-phone-detail.png)

# End to end with Bryan's real BCI statements (Mac, 2026-11-29)

This is a clean user on an isolated worktree with its own databases. Onboarding ran in manual mode: Gmail skipped, BCI chosen, and the 12 newest BCI statement PDFs (Oct 2025 to Oct 2026) uploaded in one go. The bank password was asked once.

| Step | Result |
|------|--------|
| Onboarding | All 12 PDFs were locked. One password opened them all, and analysis and plan finished in about 25 s. |
| Cartolas | 12 statements, all "Leída". The newest (Oct 2026) has 38 rows. |
| PDF | `GET /statements/{id}/pdf` returned 200 with `X-Pdf-Locked: false` and an unencrypted PDF. "Abrir PDF" opens it in a new tab. |
| Movimientos | 108 rows, all with source Cartola (Belo has 0 because Belo is not connected). |
| Search "uber" | 11 rows, all from the Oct 2026 statement. |
| Agent | The question "¿Cuánto gasté en Uber en los últimos 6 meses…?" called `search_transaction_history`. The agent's count and total match `GET /transactions?text=uber`, and it named the source statement. |

![Onboarding upload](evidence/e2e/01-onboarding-upload-step.png)
![Onboarding summary](evidence/e2e/02-onboarding-final-summary.png)
![Cartolas](evidence/e2e/03-statements-list.png)
![Cartolas, phone](evidence/e2e/04-statements-list-phone.png)
![Statement detail](evidence/e2e/05-statement-detail.png)
![Movimientos](evidence/e2e/06-transactions-default.png)
![Movimientos, Cartolas filter](evidence/e2e/07-transactions-source-cartolas.png)
![Movimientos, search uber](evidence/e2e/08-transactions-search-uber.png)
![Movimientos, phone](evidence/e2e/09-transactions-phone.png)
![Agent run](evidence/e2e/10-agent-run-detail.png)
![Agent run, history tool step](evidence/e2e/11-agent-run-search-tool-step.png)
