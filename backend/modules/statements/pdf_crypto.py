import asyncio
from io import BytesIO

from pypdf import PasswordType, PdfReader, PdfWriter
from pypdf.errors import PdfReadError

from modules.statements.errors import StatementParseError, WrongPdfPasswordError

UNREADABLE_PDF = "no es un PDF legible"


def is_encrypted(pdf: bytes) -> bool:
    try:
        return PdfReader(BytesIO(pdf)).is_encrypted
    except PdfReadError as error:
        raise StatementParseError(UNREADABLE_PDF) from error


async def decrypt(pdf: bytes, password: str) -> bytes:
    return await asyncio.to_thread(_decrypt, pdf, password)


def _decrypt(pdf: bytes, password: str) -> bytes:
    try:
        reader = PdfReader(BytesIO(pdf))
        if not reader.is_encrypted:
            return pdf
        if reader.decrypt(password) == PasswordType.NOT_DECRYPTED:
            raise WrongPdfPasswordError
        decrypted_pdf = BytesIO()
        PdfWriter(clone_from=reader).write(decrypted_pdf)
    except PdfReadError as error:
        raise StatementParseError(UNREADABLE_PDF) from error
    return decrypted_pdf.getvalue()
