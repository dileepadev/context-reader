"""Small documents, built when a test needs them."""

import io

import docx
import pymupdf


def make_pdf(*pages: str, locked: bool = False) -> bytes:
    pdf = pymupdf.open()
    for text in pages:
        pdf.new_page().insert_text((72, 72), text)
    if not locked:
        return bytes(pdf.tobytes())
    encryption = pymupdf.PDF_ENCRYPT_AES_256
    return bytes(pdf.tobytes(encryption=encryption, user_pw="user", owner_pw="owner"))


def make_docx(*paragraphs: str, table: list[list[str]] | None = None, after: str = "") -> bytes:
    document = docx.Document()
    for text in paragraphs:
        document.add_paragraph(text)
    if table:
        grid = document.add_table(len(table), len(table[0]))
        for row, values in zip(grid.rows, table, strict=True):
            for cell, value in zip(row.cells, values, strict=True):
                cell.text = value
    if after:
        document.add_paragraph(after)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()
