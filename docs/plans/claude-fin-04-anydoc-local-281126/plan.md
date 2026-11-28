# Statement PDFs: local AnyDoc only

Bryan chose option 2: the statement pipeline (module 04) parses PDFs with the local
`firecrawl-anydoc` library only. No hosted OCR and no network call.

## Decisions

- **Parser.** `PdfMarkdownParser` calls `anydoc.to_markdown_bytes(pdf, "pdf", ocr="reject")`.
  The pypdf decryption step stays before the parse, because AnyDoc cannot open encrypted PDFs.
- **Scanned PDFs.** AnyDoc raises `NeedsOcrError`. The parser raises `StatementParseError`
  with the reason "the pdf is a scanned image, upload the original pdf from your bank".
  The service stores that reason in `statements.error`, so the API shows it to the user.
- **Hard time limit (security review).** Each conversion runs in a child process
  (`python -I -c`, imports only `anydoc`). The parser kills the process at
  `BELO_PDF_PARSER__TIMEOUT_S` (default 60 s), so a hostile PDF cannot hold a slot forever.
- **Settings.** The `FIRECRAWL` group becomes `PDF_PARSER` with `MAX_CONCURRENCY` and
  `TIMEOUT_S`. `BELO_FIRECRAWL__API_KEY`, `BASE_URL` and `HOSTED_OCR` are removed.
- **Errors.** `PdfParserUnavailableError` (502) is removed, because no remote service is left.

## Tasks

- [x] Remove the hosted OCR path and its settings.
- [x] Run AnyDoc in a child process with a timeout.
- [x] Store the parse reason on the failed statement.
- [x] Update `.env.example` and the tests (remove the fake Parse server).
