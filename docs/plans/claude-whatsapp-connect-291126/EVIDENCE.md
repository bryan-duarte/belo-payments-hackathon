# Evidence: WhatsApp connection workflow (Powered by Kapso)

Real console build (`next build && next start`) against the local backend and Postgres.
Kapso is replaced by a local server that answers like the real sandbox sessions and
platform APIs (shapes checked against Kapso with our key). Screenshots at 2x.

## Onboarding (optional step)

Benefits, number field, "Ahora no", own-number option and Powered by Kapso:

![Onboarding benefits](evidence/01-onboarding-benefits-desktop.png)

A number without country code is refused in Spanish:

![Invalid number](evidence/02-onboarding-invalid-number.png)

Activation code, "Abrir WhatsApp" (wa.me link with the code), QR for desktop, 15-minute timer:

![Activation code](evidence/03-onboarding-activation-code-desktop.png)

When Kapso reports the session active, the card answers the step by itself and onboarding finishes:

![Connected, onboarding continues](evidence/04-onboarding-connected-continues-desktop.png)

Phone (390 px): benefits, code, then "Ahora no" skips the step:

![Phone benefits](evidence/05-onboarding-benefits-phone.png)
![Phone code](evidence/06-onboarding-activation-code-phone.png)
![Phone skipped](evidence/07-onboarding-skipped-phone.png)

## Console: Ajustes, WhatsApp

Not connected:

![Console disconnected](evidence/08-console-disconnected-desktop.png)

Waiting for the code:

![Console pending](evidence/09-console-pending-code-desktop.png)

Connected (flips by itself), with Cambiar número and Desconectar:

![Console connected](evidence/10-console-connected-desktop.png)
![Console connected phone](evidence/11-console-connected-phone.png)

Expired code and a fresh one:

![Code expired](evidence/12-console-code-expired-desktop.png)
![New code](evidence/13-console-new-code-desktop.png)

## Own WhatsApp Business number (blinka's Kapso setup link)

"Conectar mi número" opens Kapso's Meta signup; Kapso redirects to the callback, which
confirms the number and returns to where the user started:

![Own number option](evidence/14-onboarding-own-number-option.png)
![Callback confirming](evidence/15-callback-confirming.png)
![Own number connected in onboarding](evidence/16-onboarding-own-number-connected.png)

A failed signup shows the reason:

![Callback error](evidence/17-callback-error.png)

## Tests

`uv run pytest -q`: 460 passed (new: `test_whatsapp_activation.py`, `test_whatsapp_business.py`,
first-message activation in `test_whatsapp_webhooks.py`). `biome check` and `next build` pass.

## Belo MCP in the same onboarding step

Bryan asked to show the Belo MCP connection next to WhatsApp. It reuses the existing
`POST /belo/connect` and returns to onboarding after Belo's OAuth:

![WhatsApp and Belo MCP, desktop](evidence/18-onboarding-whatsapp-and-belo-mcp-desktop.png)
![WhatsApp and Belo MCP, phone](evidence/19-onboarding-whatsapp-and-belo-mcp-phone.png)

## Follow-up: Powered by Kapso in the onboarding menu

The left onboarding menu ("Configura tu perfil financiero") now shows the Powered by Kapso badge under the step list.

![Onboarding menu with Powered by Kapso](evidence/20-onboarding-rail-powered-by-kapso.png)
