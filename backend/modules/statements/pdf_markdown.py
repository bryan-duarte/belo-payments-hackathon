import asyncio
import sys

from core.config import PdfParserSettings
from core.logging_config import get_logger
from modules.statements.errors import StatementParseError

logger = get_logger(__name__)

NEEDS_OCR_ERROR = "el PDF es una imagen escaneada, sube el PDF original de tu banco"
TIMEOUT_ERROR = "el PDF tardó demasiado en leerse"
NO_TEXT_ERROR = "el PDF no tiene texto"
NEEDS_OCR_EXIT_CODE = 3
CONVERT_ERROR_EXIT_CODE = 2

# The child imports only anydoc and never sends the PDF over the network (ocr="reject").
ANYDOC_WORKER = f"""
import sys
import anydoc

try:
    markdown = anydoc.to_markdown_bytes(sys.stdin.buffer.read(), "pdf", ocr="reject")
except anydoc.NeedsOcrError:
    sys.exit({NEEDS_OCR_EXIT_CODE})
except anydoc.ConvertError as error:
    sys.stderr.write(type(error).__name__)
    sys.exit({CONVERT_ERROR_EXIT_CODE})
sys.stdout.buffer.write(markdown.encode())
"""


class PdfMarkdownParser:
    """AnyDoc converts decrypted text PDFs to markdown on this machine, with no OCR.

    Each conversion runs in a child process that is killed at the timeout, so a hostile
    PDF cannot hold a slot forever. AnyDoc cannot open encrypted PDFs.
    """

    def __init__(self, settings: PdfParserSettings) -> None:
        self._timeout_s = settings.timeout_s
        self._slots = asyncio.Semaphore(settings.max_concurrency)

    async def markdown(self, pdf: bytes, filename: str) -> str:
        async with self._slots:
            markdown = await self._convert(pdf, filename)
        if not markdown.strip():
            raise StatementParseError(NO_TEXT_ERROR)
        return markdown

    async def _convert(self, pdf: bytes, filename: str) -> str:
        worker = await asyncio.create_subprocess_exec(
            sys.executable,
            "-I",
            "-c",
            ANYDOC_WORKER,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(worker.communicate(pdf), self._timeout_s)
        except TimeoutError:
            worker.kill()
            await worker.wait()
            logger.warning("pdf_parse_timeout", filename=filename, timeout_s=self._timeout_s)
            raise StatementParseError(TIMEOUT_ERROR) from None
        if worker.returncode == 0:
            return stdout.decode()
        if worker.returncode == NEEDS_OCR_EXIT_CODE:
            raise StatementParseError(NEEDS_OCR_ERROR)
        if worker.returncode == CONVERT_ERROR_EXIT_CODE:
            raise StatementParseError(stderr.decode())
        logger.error("pdf_parse_crashed", filename=filename, returncode=worker.returncode)
        raise StatementParseError(f"the pdf parser stopped with code {worker.returncode}")
