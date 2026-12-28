import io
import zipfile

import docx
import pytest
from samples import make_docx, make_pdf

import ingestion
from errors import AppError
from ingestion import CHUNK_SIZE, Page, clean_filename, parse, split_pages


def test_pdf_text_keeps_its_page_numbers() -> None:
    pages = parse("a.PDF", make_pdf("First page", "Second page"))
    assert [(page.number, page.text.strip()) for page in pages] == [
        (1, "First page"),
        (2, "Second page"),
    ]


def test_docx_paragraphs_and_tables_stay_in_order() -> None:
    data = make_docx("Before", "", table=[["Plan", "Price"], ["Pro", "10 EUR"]], after="After")
    (page,) = parse("a.docx", data)
    assert page.text == "Before\n\nPlan | Price\nPro | 10 EUR\n\nAfter"
    assert page.number is None


def test_merged_cells_are_read_once() -> None:
    document = docx.Document()
    table = document.add_table(1, 3)
    table.cell(0, 0).merge(table.cell(0, 1)).text = "Wide"
    table.cell(0, 2).text = "Narrow"
    buffer = io.BytesIO()
    document.save(buffer)
    (page,) = parse("a.docx", buffer.getvalue())
    assert page.text == "Wide | Narrow"


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "cp1252"])
def test_txt_in_common_encodings(encoding: str) -> None:
    (page,) = parse("a.txt", "Café, 5 €".encode(encoding))
    assert page.text == "Café, 5 €"


def zip_bomb() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"0" * 5000)
    return buffer.getvalue()


@pytest.mark.parametrize(
    ("filename", "data", "status", "code"),
    [
        ("a.exe", b"x", 422, "unsupported_file"),
        ("no-extension", b"x", 422, "unsupported_file"),
        ("a.pdf", b"", 400, "empty_file"),
        ("a.pdf", b"not a pdf", 422, "unreadable_file"),
        ("a.pdf", make_pdf("x")[:300], 422, "unreadable_file"),
        ("a.pdf", make_pdf("x", locked=True), 422, "unreadable_file"),
        ("a.docx", b"not a zip", 422, "unreadable_file"),
        ("a.docx", make_docx("x")[:300], 422, "unreadable_file"),
        ("a.docx", b"\xd0\xcf\x11\xe0 old or encrypted", 422, "unreadable_file"),
        ("a.docx", zip_bomb(), 413, "file_too_large"),
        ("a.txt", b"\x00\x01\x02", 422, "unreadable_file"),
        ("a.txt", b"\x81\x8d", 422, "unreadable_file"),
    ],
)
def test_unusable_files_are_refused(
    monkeypatch: pytest.MonkeyPatch, filename: str, data: bytes, status: int, code: str
) -> None:
    monkeypatch.setattr(ingestion, "MAX_UNPACKED_BYTES", 4000 if code == "file_too_large" else 1e9)
    with pytest.raises(AppError) as error:
        parse(filename, data)
    assert (error.value.status, error.value.code) == (status, code)


def test_chunks_are_short_overlap_and_know_their_page() -> None:
    sentences = " ".join(f"Sentence number {i} is here." for i in range(200))
    chunks = split_pages([Page(sentences, 1), Page("x" * 2500, 2), Page(" \n ", 3), Page("End", 4)])
    assert all(0 < len(chunk.text) <= CHUNK_SIZE for chunk in chunks)
    assert [chunk.index for chunk in chunks] == list(range(len(chunks)))
    assert sorted({chunk.page or 0 for chunk in chunks}) == [1, 2, 4]
    first, second = chunks[0].text, chunks[1].text
    assert first.endswith(".")
    assert second[:40] in first
    # Nothing is lost.
    joined = " ".join(chunk.text for chunk in chunks if chunk.page == 1)
    assert all(f"Sentence number {i} is here." in joined for i in range(200))


def test_filenames_lose_folders_and_control_characters() -> None:
    assert clean_filename("../../etc/re\nport.pdf") == "report.pdf"
    assert clean_filename("C:\\Users\\me\\notes.txt") == "notes.txt"
    assert clean_filename(None) == ""
    long = clean_filename("a" * 500 + ".pdf")
    assert len(long) == 200
    assert long.endswith(".pdf")
