# Polish the Slack webhook message (CER-66 follow-up)

**Created**: 2026-11-29
**Decision**: Bryan picked "Polish it, then capture" on 2026-11-29, after the first end-to-end test in the BryanLab Slack workspace.

## Why

The first real delivery to Slack worked (HTTP 200), but the message said "Prueba de Belo Agent", showed a raw UTC ISO timestamp and the raw event type, and carried no amounts or payees. The judges will see these messages.

## What

1. **Branding.** The test event and its label say Kalendium. The webhook `User-Agent` is `Kalendium-Webhooks/1.0`. `run.stopped` gets a Spanish label.
2. **Header.** One emoji per event type before the label (for example a raised hand for a pending approval).
3. **Facts.** A Block Kit field grid with what the reader needs to act: amount in Chilean format, payee and account for payments; bank and row counts for statements; banks for onboarding; policy version; source and reason for held messages; planned date for detected bills; priority and detail for suggestions. Empty facts are dropped.
4. **Button.** "Revisar y aprobar" (primary) on a pending approval, "Abrir en Kalendium" on the rest, linking to the matching console page under `BELO_BELO__CONSOLE_URL`.
5. **Time.** The footer is `Kalendium · <!date^…>`, so Slack shows the time in each reader's own time zone, with a UTC fallback.

The generic JSON format does not change.

## Files

- `backend/modules/webhooks/slack.py` (new): Slack Block Kit rendering.
- `backend/modules/webhooks/formatting.py`: labels, `render_body` takes `console_url`.
- `backend/modules/webhooks/service.py`, `backend/container.py`: pass the console URL.
- Tests: `backend/tests/test_webhook_slack_format.py` (pure) and the Slack case in `test_webhooks.py`.
