# Tasks

- [x] T1 Backend contracts: `StatementUpload`, upload limits, `UploadOptions`, `UploadForm.countries`
- [x] T2 Backend caps: `UploadBankLimitError`, `UploadFileLimitError`, distinct uploaded banks query
- [x] T3 Onboarding upload: multi-bank request, per-bank ingest, catalog banks accepted
- [x] T4 Cartolas upload service, `POST /statements/uploads`, `POST /banks/{slug}/password`, `GET /onboarding/upload-options`
- [x] T5 Memory window 730 days
- [x] T6 Frontend `MultiBankUploader` and onboarding `UploadCard`
- [x] T7 Frontend Cartolas panel, locked-bank password rows, polling while working
- [x] T8 Tests: multi-bank upload, 24-file cap, 5-bank cap, two locked banks asked in turn, Cartolas upload + password + backfill
- [x] T9 Several passwords per bank (unit added 2026-11-29): keep every password that opened a PDF, try each one before asking, a new password is added, delete clears all
- [x] T10 Test: Gmail statements are not counted or truncated by the upload caps
- [x] T11 Backend suite, Biome, Next build
- [x] T12 Evidence screenshots (desktop + 390px) with dummy PDFs, `EVIDENCE.md`

## Implementation notes

- `us-planning` and `us-implementation` are not available in this session, so the plan was
  written and executed directly in this format.
- No Alembic migration. Product head stays `a7c3e91f5d20`.
- Several passwords per bank reuse the `bank_profiles.password_enc` column: it now holds one
  Fernet token per password, separated by a space (Fernet tokens never contain spaces). An old
  row with one token reads as a list of one password, so no migration is needed.
- `save_password` accepts a password that opens any waiting PDF of the bank (not only the first),
  adds it if new, and sends every waiting PDF of the bank back to the reader, which tries each
  saved password. In onboarding, a bank with two kinds of locked PDFs gets a second password form.
- The upload caps live only in `StatementsService.check_upload_limits`, called from the two upload
  paths. The 5-bank cap counts distinct banks of statements with source `upload`; Gmail and
  WhatsApp statements are not counted.
- The Cartolas upload orchestration (`modules/onboarding/uploads.py`, `StatementUploadService`)
  sits in the onboarding module because it needs both statements and financial memory, and the
  import linter allows cross-module calls only through clients. The statements router calls it
  through `clients.onboarding`.
- `StepHandlers.uploaded` reads bank by bank. Bad files are reported per file and do not stop
  the others.
- The Gmail discovery window (`statement_months`) is unchanged: another thread owns Gmail search.
  `accounts.BELO_HISTORY_DAYS` (Belo movements) stays 365.
- Port 8021 was held by another process on this Mac, so the local evidence stack used API :8023.
- Screenshots were taken with `agent-browser` (Bryan's default browser tool, Playwright-based)
  at device scale 2.
- Pre-existing: `lint-imports` reports `modules.memory -> modules.guardrails.errors`; not touched.
