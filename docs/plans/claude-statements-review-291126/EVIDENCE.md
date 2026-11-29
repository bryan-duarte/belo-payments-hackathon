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
