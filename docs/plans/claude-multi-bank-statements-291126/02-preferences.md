# Preferences

| Question | Answer | Source |
|---|---|---|
| Onboarding bank selector limit | Stays at 10 (`MAX_CHOSEN_BANKS`) | Bryan, 2026-11-29 |
| Distinct banks with uploaded statements per user | At most 5, enforced on the server with a Spanish error, shown in the UI | Bryan, 2026-11-29 |
| Files per upload | Up to 24 PDFs, across up to 5 banks | Bryan, 2026-11-29 |
| Upload UX | One card, one row per bank (max 5), add a row from the multi-country catalog, per-row file picker and count, running "N de 24 PDF", one submit | Bryan, 2026-11-29 |
| Request shape | Repeated `banks` form field aligned with `files` | Bryan allowed "repeated bank field per file or a manifest"; the repeated field is the simplest |
| Passwords in onboarding | Existing PasswordForm, asked per locked bank in turn | Bryan, 2026-11-29 |
| Cartolas page | "Subir cartolas" panel with the same uploader, new multi-bank endpoint, inline password per locked bank, memory backfill after upload | Bryan, 2026-11-29 |
| Memory window | `WINDOW_DAYS` 365 -> 730. Gmail discovery window stays as is (Gmail thread owns it) | Bryan, 2026-11-29; coordinator note |
| Several passwords per bank | Keep every password that opened a PDF of the bank (deduped, encrypted); try each before asking; a new one is added, not replaced; retry other locked PDFs of the bank; DELETE clears all | Bryan, decision card, 2026-11-29 |
| Scope of the caps | 24 PDFs and 5 banks apply only to manual uploads (onboarding card, Cartolas uploader), never to Gmail | Bryan, 2026-11-29 |
| Language | Spanish (Chile) for all user-facing text | Project rule |
| Design | DESIGN.md: Poppins headers, no needless borders, no colored left borders, consistent margins | Bryan, 2026-11-29 |
