# Tasks

- [x] Research current bank lists per country (Nov 2026)
- [x] Backend catalog with unique stored names (`bank_catalog.py`)
- [x] Extend `BankSelectForm` contract, keep old stored forms loadable, raise limit to 10
- [x] Country picker + per-country panels + "Otro" in the onboarding card
- [x] Agent copy mentions several countries
- [x] Tests: catalog order, uniqueness, Chilean names unchanged, country suffix, limit 10, old form loads
- [x] Full backend suite (390 passed), Biome, Next build
- [x] Screenshot evidence (desktop + 390px phone) in `EVIDENCE.md`

## Implementation notes

- `us-implementation` is not available in cloud sessions, so the plan was executed directly in this format.
- No Alembic migration. Product head stays `a7c3e91f5d20`.
- Legacy forms (stored before this change, without `countries`) render the old flat chip list.
- Chips pressed state gets a darker hover (`aria-pressed:hover:bg-graphite`) so a pressed chip never looks unpressed under the pointer.
