# 04.2 Frontend

## `components/statements/MultiBankUploader.tsx`

- Props: initial banks, catalog (`UploadOptions`), optional known banks, submit label,
  `onSubmit(rows)` that returns a promise, optional `onCancel`.
- One row per bank: name, "Elegir PDF" picker (native input hidden behind a Spanish label),
  file count and names, "Quitar".
- "Agregar banco": a select with the user's known banks and the catalog grouped by country.
  Disabled at 5 rows with a note.
- Footer: "N de 24 PDF" and "N de 5 bancos" (aria-live), one submit.
- Client checks: more than 24 files gives an inline error and the pick is not applied.
- Server errors (for example the 5-bank cap) show inline with `role="alert"`.

## Onboarding

- `UploadCard` wraps the uploader and calls `api.uploadStatements(rows)`.
- `BankSelectCard` "Prefiero subir los PDF" opens it with the chosen banks (first 5).

## Cartolas (`/statements`)

- "Subir cartolas" panel (toggle button in the header) with the uploader.
- "Cartolas con clave" section: one row per bank with `needs_password` statements,
  a password field and "Abrir". A wrong password gives an inline error.
- The list polls every 3 s while a statement is still working.
