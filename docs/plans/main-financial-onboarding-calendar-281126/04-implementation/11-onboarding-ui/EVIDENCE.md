# Onboarding UI: screenshot evidence

Captured on 2026-11-28 with the frontend (`next dev`) on port 3011 and the backend from this branch on port 8011, against a fresh product database (`belo_product_ui11`, head `17feba4a6bae`).

How each screen was reached:

- Screens 01 to 06 come from the real wizard: a new nickname user signs in, the console gate sends them to `/onboarding`, and every message after that arrives through `/onboarding/events`.
- No Composio keys are set locally, so "Conectar Gmail" returns a 502 and shows the inline error (02). The user then picks "Ahora no".
- The PDF in 04 to 06 is a blank, password-protected test PDF. Its password unlocks it, but it has no movements, so the agent asks for an upload again (06).
- Screens 07 to 11 use a second user whose analyze and plan messages were inserted into the test database, because the local narrator and parser keys are not valid. The WhatsApp error (08), the "Ahora no" answer, the final summary (09) and the console gate for a finished user (10) all run against the real backend.

## 1. Welcome and Gmail card

![Welcome message and the Gmail card](evidence/01-welcome-gmail.png)

## 2. Gmail connect fails: inline error

![Inline error under the Gmail buttons](evidence/02-gmail-error.png)

## 3. Bank pills, with another bank added

![Bank pills, three picked](evidence/03-banks.png)

## 4. Upload card

![Upload card with a bank select and a PDF input](evidence/04-upload.png)

## 5. Wrong password: the agent asks again

![Wrong password message and a new password card](evidence/05-wrong-password.png)

## 6. Right password, nothing readable: upload again

![Upload card offered again](evidence/06-no-statements-upload-again.png)

## 7. Profile summary, calendar summary and WhatsApp card

![Facts list, calendar items and the WhatsApp card](evidence/07-summary-and-whatsapp.png)

## 8. Invalid phone: inline error

![Phone format error](evidence/08-whatsapp-error.png)

## 9. Done, with links to the calendar and the memories

![Final message with two links](evidence/09-done.png)

## 10. A finished user stays in the console

![The inbox opens for a finished user](evidence/10-finished-user-stays-in-console.png)

## 11. Phone width

![Final step at 390 px](evidence/11-mobile-done.png)
