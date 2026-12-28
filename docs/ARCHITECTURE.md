# Architecture

This document describes how ContextReader works, and why it is built this way.

## System Overview

1. **Frontend** — A Next.js 16 app for uploading documents and asking about them
2. **Backend** — A FastAPI service that reads documents, finds passages and streams answers
3. **Storage** — ChromaDB, embedded in the backend, on disk
4. **Models** — An embedding model and a chat model, on Azure OpenAI by default

```text
┌──────────────────┐                     ┌──────────────────────┐
│    Next.js 16    │    POST /upload     │       FastAPI        │
│    (browser)     │ ──────────────────► │      (backend)       │
│                  │    GET /documents   │                      │
│  • Documents     │ ◄─────────────────► │  • Ingestion         │
│  • Chat          │                     │  • Injection checks  │
│  • Citations     │   GET /chat (SSE)   │  • Retrieval         │
│  • Tokens, cost  │ ◄────────────────── │  • Streamed answers  │
└──────────────────┘                     └──────────┬───────────┘
                                                    │
                                  ┌─────────────────┼─────────────────┐
                                  │                 │                 │
                            ┌─────▼─────┐     ┌─────▼─────┐     ┌─────▼─────┐
                            │ ChromaDB  │     │ Embedding │     │   Chat    │
                            │ (on disk) │     │   model   │     │   model   │
                            └───────────┘     └───────────┘     └───────────┘
```

The browser talks to the backend directly.
The Next.js server only delivers the page.

## Data Flow

### Document Ingestion

```text
File (PDF, DOCX, TXT)
    │   Larger than MAX_UPLOAD_MB → refused before the body is read
    ▼
Document ID = hash of the content → already stored? Then nothing else happens
    │
    ▼
Text, page by page (PyMuPDF), with tables (python-docx), or decoded (plain text)
    │   Damaged, locked, or without text (a scan) → refused with the reason
    ▼
Chunks (RecursiveCharacterTextSplitter: 1000 characters, 200 overlap), each from one page
    │
    ▼
Embeddings, up to 256 chunks per call
    │
    ▼
ChromaDB, cosine space, one collection per embedding model
```

A document is embedded completely before anything is stored, and its first chunk is stored last.
That chunk is what makes a document show up, so an upload that is cut off leaves nothing half-finished in the list.

### Question and Answer

```text
Question
    │
    ▼
Checks: empty, too long, prompt injection → refused with a reason, nothing is sent anywhere
    │
    ▼
Embedding of the question
    │
    ▼
The 5 closest chunks (cosine distance)
    │
    ▼
Guardrail: chunks with a distance above 0.75 are dropped
    │
    ├── None left → "I don't have enough information", the chat model is not called
    ▼
Prompt: rules in the system message, passages and question in the user message
    │
    ▼
Streamed answer (Server-Sent Events): sources, then text, then citations, tokens and cost
```

When the reader leaves or presses Stop, the backend closes the model's stream, so no more tokens are used.

## Component Design

### Backend Modules

| Module | Responsibility |
| --- | --- |
| `main.py` | Routes, shared resources, CORS |
| `config.py` | Settings from the environment and `.env` |
| `ingestion.py` | Reads files, splits them, embeds and stores the chunks |
| `store.py` | Everything that touches ChromaDB |
| `retrieval.py` | Similarity search and the guardrail |
| `sanitizer.py` | Checks questions: length and prompt injection |
| `prompts/` | Versioned prompt templates, and how passages are put into them |
| `streaming.py` | The answer as Server-Sent Events, and which citations are real |
| `ai_client.py` | Azure OpenAI and compatible servers: retries, batches, errors |
| `demo_client.py` | The offline demo provider, also used by the tests |
| `ai_types.py` | What a model provider has to offer |
| `cost_tracker.py` | Tokens and estimated cost per request, with the price list |
| `evaluation.py` | Retrieval signals per question |
| `logging_config.py` | JSON logs and request IDs |
| `limits.py` | Refuses uploads that are too large |
| `errors.py` | One format for every error |

### Frontend

| File | Responsibility |
| --- | --- |
| `Workspace` | The page: which documents there are, and what is being uploaded |
| `DocumentList`, `FileUpload` | The list, and adding files by picking or dropping |
| `ChatWindow` | Questions, answers, the question box and the Stop button |
| `Answer` | One answer in each of its states |
| `SourceCitation` | A citation mark, and the passage it opens |
| `TokenUsage` | Tokens, cost and time |
| `lib/api.ts` | API client: `fetch`, and uploads |
| `lib/sse.ts` | Reads a stream of events with `ReadableStream` and `getReader()` |
| `lib/citations.ts` | Splits an answer into text and citations |

## Logs

Each file has one JSON object per line, and `request_id` connects them.

| File | One line per | Contents |
| --- | --- | --- |
| `app.jsonl` | Request | Endpoint, status, latency, tokens, prompt version, guardrail, outcome |
| `cost.jsonl` | Model use | Models, tokens, estimated cost |
| `retrieval.jsonl` | Question | Distances, chunks kept, which were cited, length of the question |

`cited_share` is the share of the passages given to the model that its answer cites.
It is a signal for retrieval precision, not a measurement of it.

A cost is `null` when the model isn't in the price list in `cost_tracker.py`.

## Design Decisions

### Why ChromaDB Over Other Vector Stores?

- **No extra server** — It runs inside the backend and keeps its data in a folder
- **Enough for this size** — It handles thousands of documents on one computer

The price is that only one backend process can use the folder.

### Why SSE Over WebSockets?

- **One direction is enough** — A question goes out as a normal request, and the answer streams back
- **Plain HTTP** — It works through proxies, and can be tried with `curl`

### Why Is the Document ID a Hash?

Uploading the same file twice doesn't cost anything and doesn't return the same passages twice.
A changed file is a new document.

### Why One Collection per Embedding Model?

Vectors from different models can't be compared.
After a change of the embedding model the app starts with an empty list, and shows the old documents again when the model is changed back.

### Why Versioned Prompt Templates?

Every answer and every log line says which prompt wrote it.
A released version is never edited: a change gets a new number.

### Why Check Citations?

Models sometimes cite a passage that doesn't exist.
Only numbers of passages that were sent to the model count, and the web app warns when an answer names no source.

### Why Doesn't the Demo Use a Small Model?

The demo has to work offline, right away and with the same result each time, because the tests use it as well.
It matches words, so it needs a looser guardrail (0.9).

## Prompt Injection

There is no complete protection against it. These layers make it harder and limit the damage:

1. Questions are searched for common attack phrases, also when they are hidden with invisible or lookalike characters.
2. Rules are in the system message. Document text is only in the user message, marked as data.
3. Document text can't imitate the marks around passages, such as `[Chunk 9]`.
4. The model has no tools. The worst result is a wrong answer.
5. The web app shows answers as plain text, so a document can't add links, images or scripts to the page.

A document can still contain false statements, and a model may repeat them.
[TESTING.md](TESTING.md#results-with-a-real-model) has an example.

## Limits

- **No sign-in** — Everyone who can reach the app sees all documents.
- **One backend process** — See ChromaDB above.
- **Each question stands alone** — The model doesn't see earlier questions, so "And the second one?" doesn't work.
- **No text recognition** — Scanned PDFs are refused.
- **Documents can't be deleted in the app** — [DEPLOYMENT.md](DEPLOYMENT.md#data-and-backups) says how to start over.

For more users or documents, the first steps would be sign-in with documents per user, a vector store with its own server, and reading files in a background job.
