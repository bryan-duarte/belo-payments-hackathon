# Tasks

- [ ] T1 Backend contracts: `StatementUpload`, upload limits, `UploadOptions`, `UploadForm.countries`
- [ ] T2 Backend caps: `UploadBankLimitError`, `UploadFileLimitError`, distinct uploaded banks query
- [ ] T3 Onboarding upload: multi-bank request, per-bank ingest, catalog banks accepted
- [ ] T4 Cartolas upload service, `POST /statements/uploads`, `POST /banks/{slug}/password`, `GET /onboarding/upload-options`
- [ ] T5 Memory window 730 days, `statement_months` up to 24
- [ ] T6 Frontend `MultiBankUploader` and onboarding `UploadCard`
- [ ] T7 Frontend Cartolas panel, locked-bank password rows, polling while working
- [ ] T8 Tests: multi-bank upload, 24-file cap, 5-bank cap, two locked banks asked in turn, Cartolas upload + password + backfill
- [ ] T9 Backend suite, Biome, Next build
- [ ] T10 Evidence screenshots (desktop + 390px) with dummy PDFs

## Implementation notes

(filled during implementation)
