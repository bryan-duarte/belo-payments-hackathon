import asyncio

import anydoc

from core.config import FirecrawlSettings
from core.logging_config import get_logger
from modules.statements.errors import PdfParserUnavailableError, StatementParseError

logger = get_logger(__name__)

PDF_FORMAT = "pdf"
HOSTED_OCR = "hosted"
NEEDS_OCR_ERROR = "the pdf is scanned and needs ocr"


class PdfMarkdownParser:
    """AnyDoc converts text PDFs locally. Only scanned PDFs go to Firecrawl Parse, if enabled.

    AnyDoc cannot open encrypted PDFs, so it takes decrypted bytes only.
    """

    def __init__(self, settings: FirecrawlSettings) -> None:
        self._settings = settings
        self._slots = asyncio.Semaphore(settings.max_concurrency)

    async def markdown(self, pdf: bytes, filename: str) -> str:
        async with self._slots:
            try:
                markdown = await asyncio.to_thread(anydoc.to_markdown_bytes, pdf, PDF_FORMAT)
            except anydoc.NeedsOcrError as error:
                markdown = await self._hosted_ocr(pdf, len(error.pages), error.page_count)
            except anydoc.ConvertError as error:
                raise StatementParseError(type(error).__name__) from error
        if not markdown.strip():
            raise StatementParseError("the pdf has no text")
        return markdown

    async def _hosted_ocr(self, pdf: bytes, ocr_page_count: int, page_count: int) -> str:
        if not self._settings.hosted_ocr:
            raise StatementParseError(NEEDS_OCR_ERROR)
        logger.info("pdf_hosted_ocr", ocr_pages=ocr_page_count, pages=page_count)
        api_key = self._settings.api_key.get_secret_value() if self._settings.api_key else None
        try:
            return await asyncio.to_thread(
                anydoc.to_markdown_bytes,
                pdf,
                PDF_FORMAT,
                ocr=HOSTED_OCR,
                api_key=api_key,
                api_url=self._settings.base_url,
            )
        except anydoc.HostedError as error:
            raise PdfParserUnavailableError(type(error).__name__) from error
        except anydoc.ConvertError as error:
            raise StatementParseError(type(error).__name__) from error
