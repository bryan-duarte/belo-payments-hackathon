# Financial memory generator

| | |
|---|---|
| **What changes** | The statement transactions become financial facts (semantic) and financial events (episodic). Each active fact also becomes a short memory that every agent recalls. |
| **Who notices** | The user sees the facts in the wizard summary and on `/memories`. The agents see them in their prompts. |
| **Files** | 23 new · 6 edited · 0 deleted |
| **Depends on** | [Foundation](../01-foundation/spec.md), [Statement pipeline](../04-statements/spec.md) |

## Today → Proposed

**Today.** The memories come only from agent runs and approval notes, up to 3 short drafts per run. Nothing reads the spending history.

**Proposed.** `FinancialMemoryClient.generate(owner_id, mode)` runs a five-layer pipeline. Code calculates every number and every identity. The Decisions API answers every classification. Claude writes only the names and the sentences.

```mermaid
flowchart LR
  T[statement_transactions] --> L1[L1 normalize\nmerchant_key, refunds]
  L1 --> L25[L2.5 classify merchants\nDecisions, cached]
  L25 --> L2[L2 signals\nrecurrence, traits, income,\nanomalies, life events]
  L2 --> S[Decisions score\nepisodic salience]
  L2 --> L3[L3 Claude prose\nstatements, titles, narratives]
  S --> L4[L4 reconcile\nnew / confirm / update / weaken / retire]
  L3 --> L4
  L4 --> DB[(financial_facts\nfinancial_events)]
  DB --> BR[bridge to memories]
```

> [!DECISION]
> The calendar planner in [Calendar](../06-calendar/spec.md) replaces the Vera L5 attention stage. Product holdings are out of scope.

## Files

| File | Change | +/− | What happens |
|---|---|---|---|
| `backend/contracts/financial_memory.py` | `NEW` | `~+170` | Signal, merchant profile, fact, event, profile and report DTOs. |
| `backend/modules/financial_memory/models.py` | `NEW` | `~+75` | `MerchantProfileRow`, `FinancialFactRow`, `FinancialEventRow` (agent DB). |
| `backend/modules/financial_memory/repository.py` | `NEW` | `~+160` | Facts, events and the merchant cache. |
| `backend/modules/financial_memory/normalize.py` | `NEW` | `~+90` | `merchant_key`, direction, refund pairing. |
| `backend/modules/financial_memory/merchant_classifier.py` | `NEW` | `+77` | Decisions questions per merchant, defaults, cache. |
| `backend/modules/financial_memory/signals/recurrence.py` | `NEW` | `+73` | Cadence bands, regularity, `expected_next`. |
| `backend/modules/financial_memory/signals/traits.py` | `NEW` | `~+220` | Affinity, category preference, brand switch, weekday, ticket size, volatility, round amount, channel, social transfer. |
| `backend/modules/financial_memory/signals/income.py` | `NEW` | `~+80` | Salary recurrence, `income_event`, `windfall`, `income_change`. |
| `backend/modules/financial_memory/signals/anomalies.py` | `NEW` | `~+90` | `amount_profile`, `spend_anomaly`, `acquisition`, `day_of_month_anchor`. |
| `backend/modules/financial_memory/signals/life_events.py` | `NEW` | `~+190` | Domain clusters, new commitment, housing change, financial stress. |
| `backend/modules/financial_memory/signals/stats.py` | `NEW` | `~+35` | `day_gaps`, `mad`, `signal_id`, currency threshold table. |
| `backend/modules/financial_memory/signals/__init__.py` | `NEW` | `~+40` | `detect_signals(txns, profiles, facts, window)`. |
| `backend/modules/financial_memory/salience.py` | `NEW` | `~+40` | Decisions `score` question per episodic signal. |
| `backend/modules/financial_memory/interpret.py` | `NEW` | `~+120` | Claude semantic statements and episodic titles. Id echo, partial accept, fallbacks. |
| `backend/modules/financial_memory/reconcile.py` | `NEW` | `~+260` | Semantic and episodic reconciliation, drift, promotion, evidence links. |
| `backend/modules/financial_memory/profile.py` | `NEW` | `~+80` | `FinancialProfile` for agents and the planner. |
| `backend/modules/financial_memory/service.py` | `NEW` | `~+140` | `generate`, `profile`, `facts`, `events`. Per-owner lock. |
| `backend/modules/financial_memory/errors.py` | `NEW` | `~+10` | `MemoryGenerationError`. |
| `backend/modules/prompts/financial_semantic.py` | `NEW` | `~+45` | The fact statement prompt. |
| `backend/modules/prompts/financial_episodic.py` | `NEW` | `~+45` | The event title and narrative prompt. |
| `backend/clients/financial_memory.py` | `NEW` | `~+40` | `FinancialMemoryClient` facade. |
| `backend/api/routers/financial_profile.py` | `NEW` | `~+40` | `GET /financial-profile`, `POST /financial-profile/regenerate`. |
| `backend/alembic/versions/agent/<rev>_financial_memory.py` | `NEW` | `~+80` | Create the three agent DB tables. |
| `backend/contracts/memory.py` | `EDIT` | `~+1 −0` | `MemorySource.STATEMENT`. |
| `backend/modules/memory/repository.py` | `EDIT` | `~+35 −0` | `upsert_by_source(owner_id, source, source_id, draft)`, `deactivate_by_source`. |
| `backend/modules/memory/service.py` + `backend/clients/memory.py` | `EDIT` | `~+20 −0` | Expose `upsert_fact_memory` and `retire_fact_memory`. |
| `backend/alembic/env.py` | `EDIT` | `~+1 −0` | Add `modules.financial_memory.models` to `AGENT_MODEL_MODULES`. |
| `backend/api/routers/__init__.py` | `EDIT` | `~+2 −0` | Mount `financial_profile_router`. |
| `backend/container.py` | `EDIT` | `~+10 −0` | Build the client with `StatementsClient`, `DecisionsClient`, `LlmGatewayClient`, `MemoryClient`, `EventsClient`. |

## Steps

### Unit 1 — `feat(financial-memory): store facts, events and merchant profiles`

- [ ] **1. Add the agent DB tables.** See Contracts. `financial_facts` is unique on `(owner_id, fact_key)`. `financial_events` is unique on `(owner_id, dedup_key)`. `merchant_profiles` has the primary key `merchant_key` and no owner.
    - *Done when* `alembic -n agent upgrade head` creates the three tables.
- [ ] **2. Add the repository.**
    - *Done when* a fact upsert raises its `version` by 1.

### Unit 2 — `feat(financial-memory): normalize and classify merchants with decisions`

- [ ] **3. Port the L1 normalization.** Port `merchant_key` (lowercase, strip processor prefixes, strip store codes, first 3 tokens) and refund pairing (same merchant, ±1%, 14 days). Add the Chilean prefixes `"compra "`, `"pago "` and `"mercadopago*"` to the strip list.
    - *Done when* `"MCDONALDS LAS CONDES 0234"` and `"MCDONALD'S PROVIDENCIA"` give the same key `mcdonalds`.
- [ ] **4. Write the merchant classifier.** Send one Decisions request per new merchant key. Cache the answer in `merchant_profiles`. Never cache a counterparty that `is_person` marks as a person. Every failure gives the silent default.
    - *Done when* `NETFLIX.COM` gives `commitment_kind="subscription"` and `spend_category="streaming"`.

> [!WARNING]
> Limit the classifier to 8 parallel requests. A first onboarding can hold 150 new merchants.

### Unit 3 — `feat(financial-memory): detect recurrence, traits, income and anomalies`

- [ ] **5. Port the recurrence.** Port the cadence bands, MAD regularity, amount stability and the confidence formula. Mark a recurrence as a subscription only when the profile says so.
    - *Done when* three monthly Netflix charges give a `commitment` signal with `cadence="monthly"` and a correct `expected_next`.
- [ ] **6. Port the traits.** Port all nine trait detectors with their thresholds.
    - *Done when* five McDonald's purchases in a month give `merchant_affinity` with the predicate `buys_at_mcdonalds`.
- [ ] **7. Port income and anomalies.** Include the salary recurrence, `income_event`, `amount_profile`, `spend_anomaly`, `acquisition` and `day_of_month_anchor`. Scale the USD thresholds to the currency (see the warning).
    - *Done when* a monthly salary credit gives an `income_profile` signal with its day of month.

> [!WARNING]
> Replace each Vera USD threshold ($100, $200, $500) with a per-currency table. Use CLP = USD × 900 and ARS = USD × 1000. Without this table, every CLP purchase looks like a large acquisition.

### Unit 4 — `feat(financial-memory): detect life events and score salience`

- [ ] **8. Port the life events.** Port the domain clusters (21 days, 2 or more merchants), new commitment, `income_change`, `housing_cost_change`, `windfall` and `financial_stress`.
    - *Done when* a pharmacy, a clinic and a lab within 3 weeks give a `possible` medical event.
- [ ] **9. Score the salience.** Send one Decisions `score` question (0–10) per episodic signal. Store `score / 10` as the importance. If the call fails, use 0.5.
    - *Done when* every event row has an importance.

### Unit 5 — `feat(financial-memory): write prose, reconcile and bridge to memories`

- [ ] **10. Write the interpreters.** Use one Claude call for the semantic statements and one for the episodic titles, in batches of 25 signals. Drop any id that is not in the input. Remove any number that does not match a measured value within ±5%. Use the deterministic fallback text when the model returns nothing.
    - *Done when* every fact has a statement that starts with "The user" and holds no invented number.
- [ ] **11. Port the reconciler.** Port new, confirm, update, promotion after 2 confirmations, drift (1 miss: −0.1, 2 misses: weakening, 3 misses: retired), brand-switch retirement and the evidence links.
    - *Done when* a second `daily` run on the same data changes no fact and creates no event.
- [ ] **12. Bridge to the memories.** Each `active` fact calls `memory.upsert_fact_memory(source_id=fact.id, kind=FACT, text=statement[:280], counterparty=subject_display)`. A retired fact deactivates its memory.
    - *Done when* `/memories` lists the active facts with source `statement`.

> [!WARNING]
> Never send raw statement rows to `memory.remember()`. The existing judge runs an LLM extract on free text. The bridge writes the reconciled statements directly.

### Unit 6 — `feat(financial-memory): expose the profile and the generation run`

- [ ] **13. Write the service.** `generate(owner_id, mode)` takes a per-owner `asyncio.Lock`, runs the layers, publishes `MEMORY_GENERATED` and returns a `GenerationReport`. `mode="backfill"` treats the window as full. `mode="daily"` does not.
    - *Done when* a backfill on 6 months of data finishes in under 60 s with 150 merchants.
- [ ] **14. Write `profile`.** Return the banks, cards, subscriptions with `expected_next`, top merchants by monthly spend, category shares and the salary day.
    - *Done when* `GET /financial-profile` returns the profile and the facts.

## Changes

> [!NOTE]
> Snippets are orientative.

### `backend/modules/financial_memory/merchant_classifier.py` (new)

```diff
--- /dev/null
+++ b/backend/modules/financial_memory/merchant_classifier.py
@@ -0,0 +1,77 @@
+import asyncio
+
+from clients.decisions import DecisionsClient
+from contracts.decisions import ChoiceOption, ChoiceQuestion, DecisionInput, PredicateQuestion
+from contracts.financial_memory import (
+    LIFE_DOMAINS,
+    SPEND_CATEGORIES,
+    CommitmentKind,
+    MerchantEvidence,
+    MerchantProfile,
+)
+from modules.decisions.errors import DecisionsUnavailableError
+
+CHOICE_MIN_CONFIDENCE = 0.5
+DOMAIN_THRESHOLD = 0.6
+PARALLEL_REQUESTS = 8
+
+QUESTIONS = [
+    ChoiceQuestion(
+        name="commitment_kind",
+        instructions="How does this merchant charge the user? Judge the merchant, not the amount.",
+        choices=[
+            ChoiceOption(value="bill", description="Utility, rent, telecom, insurance, tuition"),
+            ChoiceOption(value="subscription", description="Cancelable plan: streaming, gym, apps"),
+            ChoiceOption(value="habit", description="Repeat purchases with no contract"),
+            ChoiceOption(value="credit", description="Loans, installments, BNPL"),
+        ],
+    ),
+    ChoiceQuestion(
+        name="spend_category",
+        instructions="Main category of what the user buys here.",
+        choices=[ChoiceOption(value=category) for category in SPEND_CATEGORIES],
+    ),
+    PredicateQuestion(name="is_merchant_spend", instructions="Is this a purchase from a business, not a transfer, ATM, fee or card payment?"),
+    PredicateQuestion(name="is_person", instructions="Is the counterparty a private person?"),
+    PredicateQuestion(name="discount_worthy", instructions="Do consumer discounts, promos or cheaper plans plausibly exist for this merchant in Chile?"),
+    *[
+        PredicateQuestion(name=f"domain_{domain}", instructions=f"Does this merchant belong to the '{domain}' life domain?")
+        for domain in LIFE_DOMAINS
+    ],
+]
+
+
+class MerchantClassifier:
+    def __init__(self, decisions: DecisionsClient) -> None:
+        self._decisions = decisions
+        self._slots = asyncio.Semaphore(PARALLEL_REQUESTS)
+
+    async def classify(self, evidence: MerchantEvidence) -> MerchantProfile:
+        async with self._slots:
+            try:
+                answers = await self._decisions.ask(
+                    DecisionInput(data=evidence.model_dump(mode="json")), QUESTIONS
+                )
+            except DecisionsUnavailableError:
+                return MerchantProfile.silent_default(evidence.merchant_key)
+        commitment = answers.choice("commitment_kind", CHOICE_MIN_CONFIDENCE)
+        return MerchantProfile(
+            merchant_key=evidence.merchant_key,
+            commitment_kind=CommitmentKind(commitment) if commitment else CommitmentKind.HABIT,
+            spend_category=answers.choice("spend_category", CHOICE_MIN_CONFIDENCE) or "other",
+            is_merchant_spend=answers.probability("is_merchant_spend", default=1.0) >= 0.5,
+            is_person=answers.probability("is_person", default=0.0) >= 0.5,
+            discount_worthy=answers.probability("discount_worthy", default=0.0),
+            life_domains=tuple(
+                domain
+                for domain in LIFE_DOMAINS
+                if answers.probability(f"domain_{domain}", default=0.0) >= DOMAIN_THRESHOLD
+            ),
+            brand_display=evidence.brand_display,
+        )
+
+    async def classify_many(self, items: list[MerchantEvidence]) -> list[MerchantProfile]:
+        return list(await asyncio.gather(*(self.classify(item) for item in items)))
+
+
+__all__ = ["MerchantClassifier"]
```

> [!DECISION]
> `brand_display` is deterministic: the most frequent raw descriptor in title case, with store codes removed. No model writes it.

### `backend/modules/financial_memory/signals/recurrence.py` (new)

```diff
--- /dev/null
+++ b/backend/modules/financial_memory/signals/recurrence.py
@@ -0,0 +1,73 @@
+from collections import defaultdict
+from datetime import timedelta
+from statistics import median
+
+from contracts.financial_memory import Cadence, MerchantProfile, NormalizedTxn, Signal
+from modules.financial_memory.signals.stats import day_gaps, mad, signal_id
+
+CADENCE_BANDS = (  # cadence, min_gap, max_gap, min_n, min_span_days
+    (Cadence.WEEKLY, 6, 8, 6, 35),
+    (Cadence.BIWEEKLY, 13, 16, 4, 42),
+    (Cadence.MONTHLY, 27, 33, 3, 60),
+    (Cadence.QUARTERLY, 85, 95, 3, 170),
+    (Cadence.ANNUAL, 355, 375, 2, 350),
+)
+MIN_OCCURRENCES = 3
+MIN_REGULARITY = 0.75
+
+
+def detect_recurrence(
+    txns: list[NormalizedTxn], profiles: dict[str, MerchantProfile]
+) -> list[Signal]:
+    groups: dict[tuple, list[NormalizedTxn]] = defaultdict(list)
+    for txn in txns:
+        profile = profiles.get(txn.merchant_key)
+        if txn.is_debit and profile is not None and not profile.is_merchant_spend:
+            continue
+        groups[(txn.merchant_key, txn.direction, txn.currency)].append(txn)
+    return [s for group in groups.values() if (s := _recurrence(group, profiles)) is not None]
+
+
+def _recurrence(group: list[NormalizedTxn], profiles: dict[str, MerchantProfile]) -> Signal | None:
+    group = sorted(group, key=lambda txn: txn.posted_at)
+    if len(group) < MIN_OCCURRENCES:
+        return None
+    gaps = day_gaps([txn.posted_at for txn in group])
+    median_gap = median(gaps)
+    regularity = 1.0 - min(1.0, mad(gaps, median_gap) / median_gap)
+    if regularity < MIN_REGULARITY:
+        return None
+    span_days = (group[-1].posted_at - group[0].posted_at).days
+    band = next(
+        (b for b in CADENCE_BANDS if b[1] <= median_gap <= b[2] and len(group) >= b[3] and span_days >= b[4]),
+        None,
+    )
+    if band is None:
+        return None
+    cadence, _, _, min_n, _ = band
+    amounts = [txn.amount for txn in group]
+    amount_median = median(amounts)
+    stability = 1.0 - min(1.0, float(mad(amounts, amount_median) / amount_median))
+    first, last = group[0], group[-1]
+    profile = profiles.get(last.merchant_key)
+    confidence = 0.35 + 0.12 * min(len(group) - min_n, 4) + 0.25 * regularity + 0.10 * stability
+    measurement = {
+        "cadence": cadence,
+        "commitment_kind": profile.commitment_kind if profile and last.is_debit else None,
+        "spend_category": profile.spend_category if profile else None,
+        "gap_days_median": median_gap,
+        "regularity": round(regularity, 3),
+        "amount_median": str(amount_median),
+        "amount_stability": round(stability, 3),
+        "kind": "fixed" if stability >= 0.95 else "variable",
+        "currency": last.currency,
+        "occurrences": len(group),
+        "first_seen": first.posted_at.isoformat(),
+        "last_seen": last.posted_at.isoformat(),
+        "expected_next": (last.posted_at + timedelta(days=round(median_gap))).isoformat(),
+        "tolerance_days": max(3, round(0.25 * median_gap)),
+    }
+    dimension = "commitment" if last.is_debit else "income_profile"
+    return Signal(signal_id=signal_id("recurrence", last.merchant_key), type="recurrence", subject_key=last.merchant_key,
+                  subject_display=last.brand_display, dimension=dimension, measurement=measurement,
+                  evidence=tuple(txn.id for txn in group), confidence=min(confidence, 0.97))
```

## Contracts

```python
# contracts/financial_memory.py
SPEND_CATEGORIES = ("groceries", "fast_food", "restaurants", "coffee", "delivery", "health", "pharmacy",
    "fitness", "transport", "fuel", "streaming", "telecom", "utilities", "housing", "education",
    "shopping", "electronics", "travel", "entertainment", "insurance", "financial", "pets", "other")
LIFE_DOMAINS = ("medical", "childcare", "insurance", "wellness", "moving", "housing", "utility_setup",
    "lending", "investment", "gifting", "wedding", "travel", "discretionary")

class CommitmentKind(StrEnum): BILL = "bill"; SUBSCRIPTION = "subscription"; HABIT = "habit"; CREDIT = "credit"
class Cadence(StrEnum): WEEKLY = "weekly"; BIWEEKLY = "biweekly"; MONTHLY = "monthly"; QUARTERLY = "quarterly"; ANNUAL = "annual"
class FactStatus(StrEnum): PROVISIONAL = "provisional"; ACTIVE = "active"; WEAKENING = "weakening"; RETIRED = "retired"
class GenerationMode(StrEnum): BACKFILL = "backfill"; DAILY = "daily"

class MerchantProfile(StrictModel):
    merchant_key: str; commitment_kind: CommitmentKind; spend_category: str
    is_merchant_spend: bool; is_person: bool; discount_worthy: float
    life_domains: tuple[str, ...]; brand_display: str

class FinancialFact(ApiModel):                 # table financial_facts
    id: UUID; fact_key: str                    # "{dimension}#{subject_key}"
    dimension: str; subject_key: str; subject_display: str
    statement: str; structured: dict[str, object]; support: dict[str, object]
    confidence: float; status: FactStatus; version: int; updated_at: datetime

class FinancialEvent(ApiModel):                # table financial_events
    id: UUID; dedup_key: str; event_type: str; life_domain: str | None
    title: str; narrative: str; importance: float; certainty: str
    occurred_at: date; evidence: dict[str, object]; structured: dict[str, object]

class SubscriptionView(StrictModel):
    subject_key: str; display: str; amount: Money; cadence: Cadence
    expected_next: date; bank_slug: str | None; card_last4: str | None

class MerchantSpend(StrictModel):
    subject_key: str; display: str; spend_category: str
    monthly_amount: Money; visits_per_month: float; median_gap_days: float | None
    discount_worthy: float

class FinancialProfile(ApiModel):              # input of the planner and the agent tool
    banks: list[BankRef]; cards: list[str]
    subscriptions: list[SubscriptionView]; top_merchants: list[MerchantSpend]
    category_shares: dict[str, float]; salary_day: int | None
    facts: list[FinancialFact]; recent_events: list[FinancialEvent]

class GenerationReport(ApiModel):
    mode: GenerationMode; transactions: int; merchants_classified: int
    facts_new: int; facts_updated: int; facts_retired: int; events_new: int

# clients/financial_memory.py
async def generate(self, owner_id: UUID, mode: GenerationMode) -> GenerationReport
async def profile(self, owner_id: UUID) -> FinancialProfile
```

## References

The Vera root is `/Users/bryanduarte/Documents/proyectos/vera_work/subsystem-memory-gen-ai/src`.

| Source | Path | Use it for |
|---|---|---|
| Vera | `services/generation.py` (module docstring, `MemoryGenerationService`, `_process_user`, `_phase_prepare`, `_persist_reconciliation`) | The layer order, the modes and the persistence order (events first, then fact `source_refs`). |
| Vera | `services/deterministic/signal_core.py` (`normalize_transaction`, `detect_recurrence`, `_CADENCE_BANDS`, refund pairing, `detect_signals`) | Port L1 and the recurrence, anomaly and income code. |
| Vera | `services/deterministic/signal_traits.py` | Port the nine traits and their thresholds. |
| Vera | `services/deterministic/signal_life_events.py` | Port the domain clusters and the life events. |
| Vera | `services/deterministic/merchant_profile.py`, `services/llm/merchant_classifier.py` | The four classification heads, the defaults and the cache rules. Replace the LLM with the Decisions questions above. |
| Vera | `services/llm/interpret_semantic.py`, `services/llm/interpret_episodic.py`, `services/llm/schemas.py` | The prose prompts, the id echo, the numeral scrub and the fallback text. Move `salience` to Decisions. |
| Vera | `services/deterministic/reconciler.py` (`reconcile_semantic`, `reconcile_episodic`) | Port the identity keys, the drift, the promotion and the dedup. |
| Vera | `services/deterministic/scoring.py`, `evidence.py` | The confidence helpers and the evidence trimming (20 transactions). |
| This repo | `backend/modules/memory/judge.py`, `backend/modules/memory/repository.py` | The memory row shape for the bridge. |
