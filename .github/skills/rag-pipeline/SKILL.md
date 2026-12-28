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
QUERY:     Question → Embed → Search ChromaDB → Guardrail → Build Prompt → Stream GPT-4o → Citations
```

## Ingestion Procedure

1. **Parse file** — PyMuPDF for PDF, python-docx for DOCX, plain read for TXT.
2. **Chunk text** — `RecursiveCharacterTextSplitter`, 1000 characters with 200 overlap, page by page.
3. **Embed chunks** — One `ai.embed()` call per document. Never call per chunk.
4. **Store** — ChromaDB `PersistentClient`, cosine space, one collection per embedding model. Metadata includes `document_id`, `filename`, `chunk_index` and `page_number`.

Details: [Ingestion patterns](./references/ingestion-patterns.md).

## Retrieval Procedure

1. **Embed query** — Same model as ingestion.
2. **Similarity search** — `collection.query(query_embeddings=[vec], n_results=5)`.
3. **Guardrail check** — ChromaDB returns L2 distance (lower = more similar):

   ```python
   SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.75"))
   if min(scores) > SIMILARITY_THRESHOLD:
       return {"answer": "I don't have enough context...", "guardrail_triggered": True}
   ```

4. **Alternative**: Use cosine space — `metadata={"hnsw:space": "cosine"}` on collection creation.

## Streaming Generation Procedure

1. **Load prompt** — Read from `backend/prompts/{ACTIVE_PROMPT_VERSION}_system.txt`.
2. **Assemble** — System prompt + retrieved chunks (with `[Chunk N]` labels) + user question.
3. **Stream** — Use `AsyncAzureOpenAI` with `stream=True`, yield SSE events.
4. **Track** — Log `prompt_tokens`, `completion_tokens`, estimated cost to `logs/cost.jsonl`.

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
