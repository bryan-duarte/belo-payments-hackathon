# User Preferences & Decisions

## 👤 Configuration Preferences

- **Context Level**: Superficial
- **Participation Level**: Bryan picks the approach; the thread picks the defaults below.
- **Detail Level**: Neutral

## 💬 Q&A and Rationale

### 🏷️ Approach

**Q:** Where does the agent history live?
**A:** Option A, a third append-only audit Postgres with a hash chain and pgaudit.
**Decision:** New `postgres-audit` service. The app role can only `SELECT` and `INSERT`; triggers block `UPDATE`, `DELETE` and `TRUNCATE`; every row carries `prev_hash` and `hash`.
**Rejected:** B (Blinka parity on AWS) needs the deploy stack decided now. C (A plus nightly WORM export) adds an AWS dependency; it can follow later on top of A.

### 🏷️ Defaults taken by the thread

**Q:** How do events reach the audit DB?
**A:** Through an outbox in the product DB.
**Decision:** The bus handler inserts into `audit_outbox` and returns. A relay task drains it. This follows the Wave 0 rule that subscribers do no slow work inline, and no event is lost if the audit DB is down or the backend restarts.
**Rejected:** Writing to the audit DB inside the handler would slow every publisher and lose events on failure.

**Q:** Who computes the hash?
**A:** The backend, with a database guard.
**Decision:** Python computes `sha256` over canonical JSON (sorted keys, no spaces). The insert trigger checks that `prev_hash` equals the head. Verification recomputes everything in Python.
**Rejected:** Hashing inside a Postgres trigger would need Postgres and Python to agree on JSON canonicalization.

**Q:** What evidence goes with each event?
**A:** The full record at relay time.
**Decision:** Operations with all decisions, finished runs with all steps, policies with all rules. The raw event is stored unchanged next to it.
**Rejected:** Changing the emitters to carry more data would collide with CER-62 and CER-65, which also touch payments and the runner.

**Q:** Is the chain per owner or global?
**A:** Global.
**Decision:** One chain for the whole database, so deleting any owner's rows breaks it. `GET /audit/records` filters by owner; `GET /audit/verify` reports only counts and the head hash, never other owners' data.

**Q:** Retention?
**A:** Keep forever for the demo.
**Decision:** No purge job. Configurable retention is left for option C.
