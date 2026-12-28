"""Turns an uploaded file into searchable chunks: parse, split, embed, store."""

import asyncio
import hashlib
import io
import re
import threading
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import PurePath

import docx
import pymupdf
from docx.table import Table
from langchain_text_splitters import RecursiveCharacterTextSplitter

from ai_types import AIClient
from cost_tracker import ModelCall
from errors import AppError
from store import Chunk, Document, DocumentStore

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
# A small .docx can unpack to gigabytes, so the size it claims is checked before it is opened.
MAX_UNPACKED_BYTES = 200_000_000

_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ". ", " ", ""],
    keep_separator="end",  # the full stop stays with its sentence
)

# MuPDF must not be used from two threads at once.
_pdf_lock = threading.Lock()
pymupdf.TOOLS.mupdf_display_errors(False)
pymupdf.TOOLS.mupdf_display_warnings(False)


@dataclass(frozen=True)
class Page:
    text: str
    number: int | None = None  # only a PDF has fixed pages


def _unreadable(message: str) -> AppError:
    return AppError(422, "unreadable_file", message)


def parse_pdf(data: bytes) -> list[Page]:
    with _pdf_lock:
        try:
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                if pdf.needs_pass:
                    raise _unreadable("This PDF is protected by a password. Remove it first.")
                return [Page(page.get_text(), number) for number, page in enumerate(pdf, start=1)]
        except RuntimeError as error:  # the base of every MuPDF error
            raise _unreadable("This PDF is damaged and can't be read.") from error


def parse_docx(data: bytes) -> list[Page]:
    if data.startswith(b"\xd0\xcf\x11\xe0"):  # the format of .doc and of encrypted .docx files
        raise _unreadable(
            "This is an old .doc file or has a password. Save it as .docx without a password."
        )
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            unpacked = sum(entry.file_size for entry in archive.infolist())
        if unpacked > MAX_UNPACKED_BYTES:
            raise AppError(413, "file_too_large", "This document is too large once unpacked.")
        blocks = [
            _table_text(block) if isinstance(block, Table) else block.text
            for block in docx.Document(io.BytesIO(data)).iter_inner_content()
        ]
    except AppError:
        raise
    except Exception as error:  # python-docx lets zip, XML and key errors through
        raise _unreadable("This Word document is damaged and can't be read.") from error
    return [Page("\n\n".join(block for block in blocks if block.strip()))]


def _table_text(table: Table) -> str:
    rows = []
    for row in table.rows:
        cells: list[str] = []
        seen = None
        for cell in row.cells:
            if cell._tc is not seen:  # a merged cell is listed once per column it spans
                cells.append(" ".join(cell.text.split()))
            seen = cell._tc
        rows.append(" | ".join(cells))
    return "\n".join(rows)


def parse_txt(data: bytes) -> list[Page]:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        encodings = ["utf-16"]
    elif b"\0" in data:
        raise _unreadable("This is not a text file.")
    else:
        encodings = ["utf-8-sig", "cp1252"]  # cp1252: files from older Windows programs
    for encoding in encodings:
        try:
            return [Page(data.decode(encoding))]
        except UnicodeDecodeError:
            continue
    raise _unreadable("The encoding of this text file isn't supported. Save it as UTF-8.")


PARSERS: dict[str, Callable[[bytes], list[Page]]] = {
    ".pdf": parse_pdf,
    ".docx": parse_docx,
    ".txt": parse_txt,
}


def clean_filename(filename: str | None) -> str:
    """The name without folders and control characters. It is only shown, never opened."""
    name = PurePath((filename or "").replace("\\", "/")).name
    printable = "".join(character for character in name if character.isprintable())
    stem, suffix = PurePath(printable).stem, PurePath(printable).suffix
    return stem[: 200 - len(suffix)] + suffix


def split_pages(pages: list[Page]) -> list[Chunk]:
    """Splits page by page, so that every chunk can name the page it comes from."""
    chunks: list[Chunk] = []
    for page in pages:
        text = re.sub(r"\r\n?", "\n", page.text).replace("\0", "")
        for piece in _splitter.split_text(text):
            if piece.strip():
                chunks.append(Chunk(piece.strip(), len(chunks), page.number))
    return chunks


def parse(filename: str, data: bytes) -> list[Page]:
    parser = PARSERS.get(PurePath(filename).suffix.lower())
    if parser is None:
        raise AppError(422, "unsupported_file", "Only PDF, DOCX and TXT files are supported.")
    if not data:
        raise AppError(400, "empty_file", "This file is empty.")
    return parser(data)


@dataclass(frozen=True)
class IngestResult:
    document: Document
    embedding: ModelCall | None  # None when the same file had been uploaded before


async def ingest(
    filename: str | None, data: bytes, ai: AIClient, store: DocumentStore
) -> IngestResult:
    name = clean_filename(filename)
    # The ID comes from the content, so the same file is never stored twice.
    document_id = hashlib.sha256(data).hexdigest()[:32]

    # Checked before the lookup: a PDF renamed to .exe is refused, known or not.
    pages = await asyncio.to_thread(parse, name, data)
    if existing := await store.get(document_id):
        return IngestResult(existing, None)
    chunks = await asyncio.to_thread(split_pages, pages)
    if not chunks:
        raise AppError(
            400, "no_text", "No text was found in this file. Scanned pages need text recognition."
        )

    # Everything is embedded before anything is stored: a failure leaves no half document.
    embeddings = await ai.embed([chunk.text for chunk in chunks])
    document = Document(
        id=document_id,
        filename=name,
        pages=len(pages) if pages[0].number else None,
        chunks=len(chunks),
        uploaded_at=datetime.now(UTC).isoformat(timespec="milliseconds"),
    )
    await store.add(document, chunks, embeddings.vectors)
    return IngestResult(document, ModelCall(embeddings.model, embeddings.tokens))
