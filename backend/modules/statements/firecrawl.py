import asyncio
import json

import httpx

from core.config import FirecrawlSettings
from core.logging_config import get_logger
from modules.statements.errors import PdfParserUnavailableError, StatementParseError

logger = get_logger(__name__)

PARSE_PATH = "/v2/parse"
PDF_MIME_TYPE = "application/pdf"
JSON_MIME_TYPE = "application/json"
MILLISECONDS_PER_SECOND = 1000
REQUEST_TIMEOUT_MARGIN_SECONDS = 10


class FirecrawlParser:
    """Firecrawl Parse (AnyDoc). It has no password field, so it takes decrypted bytes only."""

    def __init__(
        self, settings: FirecrawlSettings, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self._settings = settings
        self._client = httpx.AsyncClient(
            base_url=settings.base_url,
            timeout=settings.timeout_s + REQUEST_TIMEOUT_MARGIN_SECONDS,
            transport=transport,
        )
        self._slots = asyncio.Semaphore(settings.max_concurrency)
        self._options = json.dumps(
            {
                "formats": ["markdown"],
                "parsers": [{"type": "pdf", "mode": "auto"}],
                "timeout": int(settings.timeout_s * MILLISECONDS_PER_SECOND),
            }
        )

    async def markdown(self, pdf: bytes, filename: str) -> str:
        if self._settings.api_key is None:
            raise PdfParserUnavailableError("BELO_FIRECRAWL__API_KEY is not set")
        files = {
            "file": (filename, pdf, PDF_MIME_TYPE),
            "options": (None, self._options, JSON_MIME_TYPE),
        }
        headers = {"Authorization": f"Bearer {self._settings.api_key.get_secret_value()}"}
        try:
            async with self._slots:
                response = await self._client.post(PARSE_PATH, headers=headers, files=files)
        except httpx.HTTPError as error:
            raise PdfParserUnavailableError(type(error).__name__) from error
        if response.status_code != httpx.codes.OK:
            logger.warning("firecrawl_parse_failed", status_code=response.status_code)
            raise StatementParseError(f"firecrawl status {response.status_code}")
        markdown = (response.json().get("data") or {}).get("markdown") or ""
        if not markdown.strip():
            raise StatementParseError("firecrawl returned no text")
        return markdown

    async def close(self) -> None:
        await self._client.aclose()
