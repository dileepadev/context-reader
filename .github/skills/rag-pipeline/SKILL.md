---
name: rag-pipeline
description: "Build or modify the RAG pipeline: document ingestion, chunking, embedding, ChromaDB storage, similarity retrieval, guardrail logic, prompt assembly, and SSE streaming generation. Use when working on ingestion.py, retrieval.py, streaming.py, or the end-to-end pipeline."
argument-hint: "Describe the pipeline change (e.g., 'add metadata filtering to retrieval')"
---

# RAG Pipeline

## When to Use

- Building or modifying the ingestion pipeline (parsing, chunking, embedding)
- Implementing or tuning retrieval logic (similarity search, guardrails)
- Working on streaming generation (prompt assembly, SSE output)
- Debugging pipeline issues end-to-end

## Pipeline Overview

```text
INGESTION: Upload → Parse → Chunk → Embed → Store in ChromaDB
QUERY:     Question → Injection Check → Embed → Search ChromaDB → Guardrail → Build Prompt → Stream Answer → Check Citations
```

## Ingestion Procedure

1. **Parse file** — PyMuPDF for PDF, python-docx for DOCX, plain read for TXT.
2. **Chunk text** — `RecursiveCharacterTextSplitter`, 1000 characters with 200 overlap, page by page.
3. **Embed chunks** — One `ai.embed()` call per document. Never call per chunk.
4. **Store** — ChromaDB `PersistentClient`, cosine space, one collection per embedding model. Metadata includes `document_id`, `filename`, `chunk_index` and `page_number`.

Details: [Ingestion patterns](./references/ingestion-patterns.md).

## Retrieval Procedure

1. **Embed query** — Same model as ingestion.
2. **Similarity search** — `store.search(vector, top_k)`, 5 chunks by default.
3. **Guardrail check** — Cosine distance, lower = more similar. Every chunk above `SIMILARITY_THRESHOLD` (0.75) is dropped. When none is left, `guardrail_triggered` is true.

Details: [Retrieval patterns](./references/retrieval-patterns.md).

## Streaming Generation Procedure

1. **Load prompt** — `load_prompt(ACTIVE_PROMPT_VERSION)` reads `backend/prompts/{version}_system.txt` and `{version}_user.txt` at startup.
2. **Assemble** — Rules in the system message. The chunks, labelled `[Chunk N]`, and the question in the user message.
3. **Stream** — `ai.stream_chat()` first, then the response starts. Events: `sources`, `token`, `done`, `error`.
4. **Track** — Citations are checked against the sources; tokens and cost go into the `done` event and `logs/cost.jsonl`.

A failure before the first event has a proper status code. A later one becomes an `error` event. When the client leaves, the model call is closed and the request is still logged.

## Error Handling

- **Empty document**: Return `400` with a clear message if parsed text is empty after extraction.
- **Unsupported file type**: Return `422` if the uploaded file is not PDF, DOCX, or TXT.
- **Embedding failure**: `ai_client.py` turns `openai.APIError` into an `AppError` with status `503`.
- **ChromaDB unavailable**: `store.py` logs the error and raises an `AppError` with status `503`.
- **All chunks filtered**: When guardrail filters everything, return the fallback message with `guardrail_triggered: true`.
- **Rate limited (429)**: Read the `retry-after` header, wait, then retry (3 attempts at most). Log the retry event.

## Key References

- [Ingestion module](./references/ingestion-patterns.md)
- [Retrieval patterns](./references/retrieval-patterns.md)
- [Prompt templates](./references/prompt-templates.md)
