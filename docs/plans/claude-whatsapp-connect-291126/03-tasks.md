# Tasks

- [x] Migration `e4a1c9d2b7f3`: activation columns, `mode`, `phone_number_id`, `webhook_id`,
      table `whatsapp_business_setups` (revises `d6a5238af8a9`, single product head).
- [x] Gateway: Kapso sandbox sessions (create, refresh), first-message activation.
- [x] Gateway: own number (customer, setup link, confirm, webhook), routing by number id,
      no PDF-only reply from own numbers.
- [x] API: `GET /whatsapp`, `PUT|DELETE /whatsapp/phone`, `POST /whatsapp/activation`,
      `POST /whatsapp/own-number`, `POST /whatsapp/own-number/confirm`.
- [x] Frontend: `WhatsAppConnect` (benefits, number, code + QR + timer, connected, own number),
      onboarding card, console page `/whatsapp`, callback `/connect/whatsapp/callback`,
      Powered by Kapso badge, nav item.
- [x] Tests: `test_whatsapp_activation.py`, `test_whatsapp_business.py`, webhook routing.
- [x] Evidence: `EVIDENCE.md`.
- [ ] Live test on Bryan's Mac with his number (real Kapso).

## Deploy notes

- Railway backend env: `BELO_KAPSO__WEBHOOK_URL=https://backend-production-2417892c.up.railway.app/webhooks/whatsapp`
  turns on "Conectar mi número". `BELO_KAPSO__CALLBACK_URL` is optional (defaults to
  `BELO_BELO__CONSOLE_URL` + `/connect/whatsapp/callback`).
