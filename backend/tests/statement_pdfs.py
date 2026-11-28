from io import BytesIO

from pypdf import PdfWriter


def blank_pdf(password: str | None = None) -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    if password is not None:
        writer.encrypt(password, algorithm="AES-256")
    pdf = BytesIO()
    writer.write(pdf)
    return pdf.getvalue()
