# Implementation Tasks

## Task Breakdown

> [!WARNING]
> Create the migration with `uv run alembic -n product revision --autogenerate -m "<msg>"`. Rebase its `down_revision` onto the latest head before merging (order 64, 62, 66, 63, 61, 65).

### [Risk engine](04-implementation/01-risk-engine/spec.md)
- [x] Extend `contracts/policy.py`: `daily_max`, `CounterpartyLimit`, `RiskSettings`, `RiskSignal`, `RuleResult.score/signals`
- [x] Extend `contracts/payments.py`: `PaymentRequest.agent_confidence`, `DecisionInput.day_spent/history/requested_at`
- [x] Write `modules/policy/risk.py` (pure signals and score)
- [x] Add rules P08 to P11 and make them waivable
- [x] Persist the new policy fields and `operations.agent_confidence`; autogenerate migration `95fad43aa785`
- [x] Feed 30 days of `AccountsClient.transactions`, today's spend and `created_at` into `DecisionInput`
- [x] Add `confidence` to the `request_payment` tool and the agent prompt
- [x] Tests: `test_risk_rules.py`, plus payments and policy storage cases
- [x] **Commit.** `feat(policy): add risk score, agent confidence, daily and counterparty limits`

### [Rules console](04-implementation/02-rules-console/spec.md)
- [x] Types for the new policy and rule-result fields
- [x] Rules page: daily limit, counterparty limits, risk threshold and confidence sliders
- [x] Show every risk signal under P10 in rule results
- [x] Check in the browser: save a policy, see a REVIEW with its signals
- [x] **Commit.** `feat(console): edit risk rules and show risk signals`
