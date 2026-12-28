# Ingestion Patterns

The code is in `backend/ingestion.py` (parse and split) and `backend/store.py` (ChromaDB).

## File Parsing

- Each format has a parser that takes the file's bytes and returns a list of `Page`.
- **PDF:** PyMuPDF (`import pymupdf`; the old name `fitz` is deprecated), one `Page` per page. MuPDF must not run in two threads at once, so there is a lock.
- **DOCX:** python-docx, paragraphs and tables in reading order (`iter_inner_content()`). The unpacked size is checked first, because a small file can unpack to gigabytes.
- **TXT:** UTF-8, UTF-16 with a byte order mark, then cp1252.
- Parsing blocks, so it runs with `asyncio.to_thread`.

| Problem | Status | Code |
| --- | --- | --- |
| Not a PDF, DOCX or TXT file | 422 | `unsupported_file` |
| Damaged, or protected by a password | 422 | `unreadable_file` |
| Empty | 400 | `empty_file` |
| No text, such as a scan | 400 | `no_text` |
| Larger than `MAX_UPLOAD_MB` | 413 | `file_too_large` |

## Chunking

```python
RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=200,
    separators=["\n\n", "\n", ". ", " ", ""],
    keep_separator="end",
)
```

- `chunk_overlap=200` prevents answers being cut off at chunk boundaries.
- Separator hierarchy: paragraph → line → sentence → word, which preserves semantic units.
- Text is split page by page, so every chunk has one exact page number. The cost: chunks don't overlap across a page break.

## Batch Embedding

```python
# CORRECT: one call for the whole document (the client splits it into batches of 256)
embeddings = await ai.embed([chunk.text for chunk in chunks])

# WRONG: one call per chunk (slow, rate-limited)
# for chunk in chunks:
#     await ai.embed([chunk.text])
```

Everything is embedded before anything is stored, so a failure leaves nothing behind.

## ChromaDB Storage

```python
collection = client.get_or_create_collection(
    collection_name(embedding_model),
    embedding_function=None,
    configuration={"hnsw": {"space": "cosine"}},
)
```

- One collection per embedding model holds all documents: vectors of different models can't be compared. After a change of model, documents have to be uploaded again.
- The document's ID is a hash of its content, so uploading a file twice stores it once.
- Metadata on every chunk: `document_id`, `filename`, `page_number` (PDF only), `chunk_index`, and the document's `pages`, `chunks` and `uploaded_at`.
- The first chunk is written last. A document is listed once that chunk exists, so a write that was cut off is never shown.
