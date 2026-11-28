# CER-66 Webhooks: screenshot evidence

Taken from the running app (`next start` + API with `BELO_WEBHOOKS__ALLOW_INSECURE_URLS=true` so local receivers are allowed), on 2026-11-28.

## 1. Endpoints and delivery log

Three endpoints: a Slack URL (detected as Slack, paused), a working local receiver (test **Delivered**, response 200), and a receiver that is down (**Retrying**, with the connection error and the next try time). The Slack test shows Retrying because the sandbox proxy blocks hooks.slack.com, which also shows the retry path.

![Endpoints and delivery log](evidence/03-endpoints-and-delivery-log.png)

## 2. Signing secret shown once after creating an endpoint

![Secret shown once](evidence/02-secret-shown-once.png)

## 3. Empty state with the add form and event picker

![Empty state and add form](evidence/01-empty-add-form.png)
