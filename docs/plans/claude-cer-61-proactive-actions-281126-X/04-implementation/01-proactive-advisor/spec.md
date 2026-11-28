# Proactive advisor

| | |
|---|---|
| **What changes** | The backend scans each user's history daily and on demand, stores suggestions with a proposed action, and publishes `suggestion.created`. |
| **Who notices** | The console user (inbox items, "Scan now"), and the audit and webhook subscribers through the event bus. |
| **Files** | ~10 new · 8 edited · 0 deleted |
| **Depends on** | Wave 0 foundation |

## Today → Proposed

**Today.** The agent only acts when the user types an instruction. Nothing looks at the history.

**Proposed.** At 12:00 UTC, or when the user presses "Scan now", the advisor finds duplicate charges, unknown merchants, upcoming bills and the subscription total. The user accepts or dismisses each one.

## Files

| File | Change | What happens |
|---|---|---|
| `backend/contracts/advisor.py` | `NEW` | `SuggestionKind`, `SuggestionSeverity`, `SuggestionStatus`, `SuggestionAction`, `SuggestionDraft`, `Suggestion`, `ScanResult`. |
| `backend/modules/advisor/detectors.py` | `NEW` | `ScanContext`, `DetectorTuning`, the four detectors, `recurring_charges`. |
| `backend/modules/advisor/{models,repository}.py` | `NEW` | `suggestions` table · `insert_new` (ON CONFLICT DO NOTHING), CAS `transition`, `scheduled_scan_lock`. |
| `backend/modules/advisor/{service,scheduler,errors,__init__}.py` | `NEW` | `AdvisorService` · `AdvisorScheduler` · `SuggestionNotFoundError`, `SuggestionStateError`. |
| `backend/clients/advisor.py` | `NEW` | `AdvisorClient`. |
| `backend/api/routers/advisor.py` | `NEW` | `POST /advisor/scan`, `GET /advisor/suggestions?status=`, `POST /advisor/suggestions/{id}/accept`, `/dismiss`. |
| `backend/alembic/versions/product/fb7ee996031e_add_advisor_suggestions.py` | `NEW` | Creates `suggestions`. |
| `backend/tests/test_advisor.py` | `NEW` | 11 tests. |
| `backend/container.py` · `backend/api/app.py` · `backend/api/routers/__init__.py` | `EDIT` | Wiring, 404/409 mapping, start and stop the schedule in the lifespan. |
| `backend/core/config.py` · `.env.example` | `EDIT` | `AdvisorSettings` (`BELO_ADVISOR__*`). |
| `backend/{clients,modules}/auth/*` | `EDIT` | `list_user_ids`. |
| `backend/alembic/env.py` | `EDIT` | Registers `modules.advisor.models`. |

## Contracts

`suggestion.created` event payload is `Suggestion` as JSON:

```json
{
  "id": "…", "kind": "unknown_merchant", "severity": "high", "status": "open",
  "title": "Unrecognized charge of 189.00 USD",
  "insight": "QPX*DIGITAL SVCS 7781 charged 189.00 USD on Nov 26. …",
  "action": {"kind": "freeze_card", "label": "Freeze Belo Visa •4242", "card_id": "card-1"},
  "evidence": ["…transfer id…"], "trigger": "manual", "run_id": null,
  "created_at": "…", "resolved_at": null
}
```

## Seeded demo result

`POST /advisor/scan` on a freshly seeded user returns five suggestions:

| Severity | Title | Action |
|---|---|---|
| warning | Netflix charged you twice | Freeze Belo Visa •4242 while you dispute it |
| high | Unrecognized charge of 189.00 USD | Freeze Belo Visa •4242 |
| high | Not enough for Inmobiliaria Palermo (650,000.00 ARS) | I'll top up |
| info | Megatlon (32,000.00 ARS) is due in about 4 days | Pay 32,000.00 ARS now (agent run) |
| info | 3 subscriptions cost you 30.97 USD a month | Reviewed |

A second scan returns none and `already_known: 5`.

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `BELO_ADVISOR__SCHEDULE_ENABLED` | `true` | Start the daily job in the lifespan. |
| `BELO_ADVISOR__DAILY_HOUR_UTC` / `DAILY_MINUTE_UTC` | `12` / `0` | When it runs. |
| `BELO_ADVISOR__WINDOW_DAYS` | `60` | History the scan reads. |
| `BELO_ADVISOR__UPCOMING_BILL_DAYS` | `7` | How far ahead `upcoming_bill` looks. |
