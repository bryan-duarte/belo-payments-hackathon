# Decisions

**Q:** Which WhatsApp connection flow should Kalendium use?
**A (Bryan, decision card):** Code flow + "Conectar mi número".
**Decision:** Default path is the Kapso sandbox number with an activation code (code, wa.me
link, QR, 15-minute timer, auto-detect). Opt-in path is blinka's Kapso setup link (Meta
embedded signup) for an own WhatsApp Business number.

**Q:** Live Kapso test with Bryan's number?
**A (Bryan, decision card):** Yes. A new sandbox session supersedes the current one; Bryan sends
the new code from his phone.

**Agent choices (reversible):**
- Console page: Ajustes, WhatsApp (`/whatsapp`), next to Webhooks and Cuenta Belo.
- Kapso sandbox sessions live on `https://app.kapso.ai/api/v1` (checked with our key: 200;
  the platform API returns 404 for them). `agent_id` is optional and left empty.
- QR code with `qrcode-generator@1.4.4` (no dependencies, MIT), rendered locally.
- Kapso logo: the official mark from Kapso's public `gokapso/agent-plugins` repository.
- Existing `whatsapp_phones` rows migrate as `active` (they were already working).
- Activation is detected two ways: polling Kapso's session status, and the first inbound
  message from a pending phone.
- If Kapso's sandbox API fails, the phone stays pending and the UI asks the user to write
  "Hola" to the number (first message activates it).
