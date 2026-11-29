# WhatsApp connection workflow (Powered by Kapso)

## Problem

The onboarding "Tu WhatsApp (opcional)" step is a bare phone input with "Guardar WhatsApp".
It does not say what the user gets from connecting, it does not prove the number is theirs,
and there is no way to connect later: a user who taps "Ahora no" can never add WhatsApp
from the console. Kapso, the engine behind WhatsApp, is not mentioned anywhere.

## Reference: blinka

Bryan's previous hackathon (`bryan-duarte/blinka-hackathon`) connected WhatsApp through Kapso
with a real connection workflow, not a phone field:

- Default path: the platform's Kapso **sandbox number**. The user registers their phone and
  activates it by sending an **activation code** from WhatsApp (Kapso sandbox sessions,
  code valid 15 minutes, `wa.me` link to open the chat). Messages are routed by sender phone.
- Opt-in path: "Conectar mi número", a Kapso setup link (Meta embedded signup) for a
  WhatsApp Business number, with a callback page.

Kapso sandbox sessions API (docs.kapso.ai, "WhatsApp Sandbox"):
`POST /api/v1/sandbox_sessions` with `{"whatsapp_sandbox_session": {"phone_number": "+569..."}}`
returns `id`, `status` (`pending_activation` | `active` | `superseded`), `activation_code`,
`activation_message`, `activation_link`, `expires_at`. `GET /api/v1/sandbox_sessions/{id}`
returns the same shape. Only numbers with an active session can message the sandbox number.

## Proposal

1. **One connection workflow, reused twice**: a `WhatsAppConnect` component with four stages:
   - *Benefits*: what WhatsApp adds (send bills and statements as PDF, the agent reads them
     and puts due dates on the calendar and payments into approvals; it answers when a file
     can't be read), plus "Powered by Kapso" with Kapso's logo.
   - *Number*: phone input (+56 default hint), "Recibir código".
   - *Activate*: the 6-character activation code, "Abrir WhatsApp" (wa.me link with the code
     prefilled), a QR code of the same link for desktop users, a 15-minute countdown and
     "Pedir otro código". The screen polls and flips by itself when Kapso reports the
     session as active (or when the first message from that phone arrives).
   - *Connected*: masked number, the Kalendium WhatsApp number to send PDFs to, "Abrir chat",
     "Cambiar número" and "Desconectar".
2. **Onboarding**: the optional WhatsApp step renders `WhatsAppConnect` inside the form card.
   "Ahora no" stays. Once connected the card answers the onboarding form, so the chat continues.
3. **Console**: new page `/whatsapp` (Ajustes → WhatsApp) with the same component, so a user
   who skipped can connect at any time.
4. **Backend**:
   - `whatsapp_phones` gains `status` (`pending` | `active`), `kapso_session_id`,
     `activation_code`, `activation_link`, `activation_expires_at`, `activated_at`.
     Existing rows become `active` (they were already working).
   - `PUT /whatsapp/phone` registers the phone and creates a Kapso sandbox session.
     `POST /whatsapp/activation` asks for a fresh code. `GET /whatsapp` refreshes a pending
     session from Kapso. `DELETE /whatsapp/phone` disconnects.
   - If the Kapso sandbox API is not reachable the phone is still registered as `pending`
     and the UI falls back to "send Hola to the number" (the first inbound message activates it).
   - The inbound webhook marks a pending phone `active` on its first message.

5. **Own WhatsApp Business number** (blinka's opt-in path, Bryan chose it on the card):
   "Conectar mi número" creates a Kapso customer (`external_customer_id` = owner id) and a
   setup link (`coexistence` + `dedicated`, Spanish). Kapso sends the user back to
   `/connect/whatsapp/callback`; the backend checks the setup link id and asks Kapso that the
   number belongs to that customer, registers the message webhook on that number (once), and
   links it. Documents that arrive at a linked business number route to its owner by
   `phone_number_id`. Kalendium never replies from a user's own number.
   The option only shows when `BELO_KAPSO__WEBHOOK_URL` is set.

## Out of scope

- Removing the Kapso webhook of an own number on disconnect (messages from an unlinked
  number are already dropped).
- Outbound reminders or approvals over WhatsApp (not built yet; the copy does not promise them).
