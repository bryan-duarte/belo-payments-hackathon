# User Preferences & Decisions

## 💬 Q&A and Rationale

### 🏷️ Approach

**Q:** How does the agent decide that an operation needs a human?
**A:** Option A, risk score + agent confidence (Bryan, 2026-11-28).
**Decision:** A deterministic P10 `risk_score` from four named signals, plus P11 `agent_confidence` from a `confidence` argument on `request_payment`. Crossing either threshold gives REVIEW. Daily and per-counterparty caps come with it. The rules page gets a form editor.
**Rejected:** B, an LLM judge: less predictable, and it adds latency and cost to every payment. C, natural-language rules on top of A: about one more day, and more surface to test.

### 🏷️ Defaults taken by this thread

**Q:** Which defaults apply where the options doc was silent?
**Decision:**
- Review threshold 0.60, minimum agent confidence 0.70 (both editable per user, 0 to 1).
- Signal weights 0.35 / 0.30 / 0.20 / 0.15 (constants in `modules/policy/risk.py`, not user-editable).
- Off-hours means 00:00 to 06:00 in `America/Argentina/Buenos_Aires`.
- Daily limit is optional and off by default, so P07's monthly-budget behaviour stays unchanged for existing users.
- Per-counterparty caps match names after trimming and case folding, the same way the blocked list does.
- All new rules give REVIEW, never BLOCK, and a human approval waives them.
- Every signal, fired or not, is stored on the rule result and shown under P10 in the console.
