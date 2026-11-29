# Multi-country bank selector in onboarding

**Created**: 2026-11-29
**Requested by**: Bryan, in the project thread "Add multi-country bank selector to onboarding".

## Why

The onboarding asked "¿Con qué bancos tienes tarjeta?" with one flat list of seven Chilean banks. People often hold two or more banks in one country and banks in more than one country (for example Chile, USA and Colombia). Neobanks and wallets (Tenpo, Mach, Nubank, Mercado Pago) also count as "my bank" for most people.

## What

1. **Countries first.** The bank card opens with a multi-select of countries: Latin America plus Estados Unidos and Canadá (21 countries). Chile is preselected. Nine common countries show at once; "Más países (12)" reveals the rest.
2. **Banks per country.** Each chosen country gets its own panel with two groups, "Bancos y tarjetas" and "Digitales y billeteras". Chips are multi-select, so a person can pick several banks in one country and banks across countries.
3. **Otro.** Every country panel has "+ Otro", which opens a text field to type any bank, neobank or wallet. The typed name joins the chips as chosen.
4. **Limit.** Up to 10 banks in total (was 6). A counter shows "N de 10 elegidos"; at 10 the rest disable with a short note.
5. **Unique names.** A bank name that exists in several countries is stored with its country outside Chile ("Santander México", "BBVA Colombia", "Nu Colombia"), so two of them never collapse into one bank profile. Chilean names stay plain, so the Chilean statement parsers keep matching (BCI, Banco Falabella).
6. **Agent copy.** The agent's question adds "Puedes elegir bancos de varios países."

The answer shape does not change (`banks: string[]`), so the rest of the onboarding (Gmail discovery, PDF upload, passwords, summary) works as before. No migration.

## Bank lists

Curated in November 2026 from each regulator's register and recent news. Notable 2025-2026 changes reflected:
- Chile: Tenpo became a licensed bank (CMF, January 2026).
- Colombia, Costa Rica, Panamá: Scotiabank's operations moved to Davivienda (closed 2025; Scotiabank left Colombia in April 2026, Davibank is the transition brand).
- México: Nu México started operating as a bank (August 2026); Banamex is separate from Citi.
- Argentina: Galicia Más (ex HSBC Argentina).
- Canadá: HSBC Canada is part of RBC, so it is not listed.

It is a shortlist, not a register. Anything missing goes through "Otro".

## Files

- `backend/modules/onboarding/bank_catalog.py` (new): the country and bank catalog and the unique-name rule.
- `backend/contracts/onboarding.py`: `BankChoice`, `BankCountry`; `BankSelectForm` gains `countries`, `default_countries`, `max_banks` (all with defaults, so stored old forms still load); `MAX_CHOSEN_BANKS = 10`.
- `backend/modules/onboarding/steps.py`, `templates.py`: build the form from the catalog; new agent copy.
- `frontend/src/components/onboarding/forms/BankSelectCard.tsx`, `BankCountryPanel.tsx` (new), `frontend/src/lib/onboardingTypes.ts`.
- `backend/tests/test_onboarding_bank_catalog.py` (new).
