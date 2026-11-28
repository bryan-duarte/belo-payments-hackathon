# Rules console

| | |
|---|---|
| **What changes** | The rules page edits every new setting, and rule results show the risk signals. |
| **Who notices** | The console user and the demo audience. |
| **Files** | 0 new · 3 edited · 0 deleted |
| **Depends on** | [Risk engine](../01-risk-engine/spec.md) |

## Files

| File | Change | What happens |
|---|---|---|
| `frontend/src/lib/types.ts` | `EDIT` | `RiskSettings`, `CounterpartyLimit`, `RiskSignal`, optional `daily_max`, `agent_confidence` |
| `frontend/src/app/(console)/rules/page.tsx` | `EDIT` | Daily limit field (empty means no limit), counterparty limit rows, two sliders with the signal weights explained |
| `frontend/src/components/runs/RuleResults.tsx` | `EDIT` | Lists each signal under its rule with `+weight` when it fired |

## Done when

- Saving the page publishes a new policy version with the counterparty limit and daily limit.
- An approval card shows P10 with all four signals and P11 with the agent's confidence.
