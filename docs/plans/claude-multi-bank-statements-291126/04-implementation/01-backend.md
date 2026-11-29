# 04.1 Backend

## Contracts

- `contracts/statements.py`: `MAX_UPLOAD_FILES = 24`, `MAX_UPLOAD_BANKS = 5`,
  `StatementUpload(bank_name, filename, content)`, `StatementUploadReceipt(statements, rejected)`,
  `BankPasswordAnswer(password)`.
- `contracts/onboarding.py`: `OnboardingUpload` is replaced by `StatementUpload`.
  `UploadForm` gets `countries`, `max_banks`, `max_files` (defaults keep old stored forms loadable).
  `UploadOptions(countries, default_countries, max_banks, max_files)`.

## Caps (statements module)

- `StatementsRepository.upload_bank_slugs(owner_id)`: distinct `bank_slug` with source `upload`.
- `StatementsService.check_upload_limits(owner_id, bank_names, file_count)` raises
  `UploadFileLimitError` (more than 24 files) or `UploadBankLimitError` (more than 5 distinct banks
  between stored uploads and this request). Both map to HTTP 422 with Spanish text.

## Onboarding

- Router: `banks: list[str]` aligned with `files: list[UploadFile]` (max 24). A count mismatch is 422.
- `OnboardingService.upload(owner_id, uploads)`: every bank must be offered by the open form
  (chosen banks or the catalog countries on the form), then the caps, then `ensure_banks`, then
  one background step `StepHandlers.uploaded(ctx, batches)` that ingests bank by bank.
- `after_ingest` already asks the next locked bank after each password answer. A test proves it
  with two locked banks.

## Cartolas

- `modules/onboarding/uploads.py` `StatementUploadService` (it needs statements and financial
  memory, which only the onboarding dependencies hold): stores each PDF, rejects bad files one by
  one, then ingests in the background and runs `GenerationMode.BACKFILL` once.
- `unlock(owner_id, bank_slug, password)`: checks and saves the password at once
  (`StatementsService.save_password`), then ingests and backfills in the background.
- Routes: `POST /statements/uploads`, `POST /banks/{bank_slug}/password`,
  `GET /onboarding/upload-options`.

## Windows

- `financial_memory.WINDOW_DAYS = 730`.
- `OnboardingSettings.statement_months` is unchanged (the Gmail thread owns discovery).
- `accounts.BELO_HISTORY_DAYS` (Belo movements, not statements) stays 365.

## Several passwords per bank

- `bank_profiles.password_enc` holds one Fernet token per saved password, joined by a space.
- `StatementsService.save_password` checks the new password against every waiting PDF of the
  bank, adds it when new, and marks the waiting PDFs `downloaded` for another read.
- `_readable_pdf` and `statement_pdf` try each saved password.
- `delete_password` sets the column to null, which clears every password.
