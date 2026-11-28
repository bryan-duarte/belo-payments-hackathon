# User Preferences & Decisions

## 💬 Q&A and Rationale

### 🏷️ Approach

**Q:** How do outgoing webhooks get built?
**A:** A. Built-in webhooks with a Slack preset (Bryan, 2026-11-28).
**Decision:** Settings page with URL, event types and secret. Events from the Wave 0 bus are signed with HMAC-SHA256 and delivered from an outbox with 3 retries and backoff. Slack URLs are detected and sent as Slack blocks. "Send test" button and a delivery log.
**Rejected:** B. Svix adds an external account and dependency. C. Slack only is not generic, which the issue asks for.

### 🏷️ Details decided while building

**Q:** One subscription per event type, or one bus subscriber?
**Decision:** One subscriber with no type filter. Filtering happens per endpoint at enqueue time, so new event types (like `suggestion.created` from CER-61) work without code changes.

**Q:** Where is the payload rendered?
**Decision:** The outbox stores the raw `DomainEvent` JSON. The body is rendered and signed at send time, so a rotated secret or a URL change applies to pending retries.

**Q:** Retry schedule?
**Decision:** 4 attempts in total: now, +10 s, +60 s, +300 s. A 2xx is success; anything else or a network error is retried. Configurable through `BELO_WEBHOOKS__MAX_ATTEMPTS` and `BELO_WEBHOOKS__RETRY_BACKOFF_S`.

**Q:** Signature format?
**Decision:** `t=<unix>,v1=<hex>` over `<unix>.<body>`, the same shape Stripe and Standard Webhooks use, so receivers can reuse existing verifiers and reject stale timestamps.
