# Project Plan

This document is the single planning source for building ContextReader v0.1.0.

## Goal

Build a production-grade RAG application that supports document upload, semantic retrieval, and streamed answers with source citations.

## How to Use This Plan

- Use the phase overview to understand sequence and expected outcomes
- Use the detailed checklist to track implementation progress
- Use the definition of done as the release gate for v0.1.0
- Keep future enhancements in the backlog section only

## Maintaining the Checklist

This checklist is a living record of implementation progress.
Update it as you complete work — do not leave it stale.

- **Before starting**: Read the relevant phase section to understand scope and exit criteria.
- **During development**: Follow the guidelines in `.github/copilot-instructions.md` and the applicable skill files.
- **After completing**: Mark the corresponding checklist item as done by changing `- [ ]` to `- [x]`.
- **After verifying**: Only mark an item `[x]` once its tests pass, behaviour is confirmed, and the code is committed.
- **Release gate**: Every item in "Definition of Done (v0.1.0)" must be `[x]` before the project is complete.

### Example

Before: `- [ ] Retrieval guardrail filtering (distance threshold 0.75)`
After:  `- [x] Retrieval guardrail filtering (distance threshold 0.75)`

## Phase Overview

| Phase | Objective | Exit Criteria |
| --- | --- | --- |
| 1. Backend Foundation | Ingest files and store retrievable embeddings | Upload, parse, chunk, embed, and retrieve paths working end-to-end |
| 2. Retrieval and Generation | Produce safe, streamed responses with citations | `/chat` streams answers with citations and guardrails enabled |
| 3. Frontend Experience | Deliver a usable chat UI with streaming and transparency | User can upload, chat, and inspect citations/token usage |
| 4. Integration and Release Readiness | Verify quality, docs, and deployment readiness | CI passes, docs are complete, and app runs through Docker Compose |

## Detailed Checklist

### Phase 1 - Backend Foundation

- [x] FastAPI project scaffolding with async endpoints
- [x] Environment configuration using `pydantic-settings` and `.env`
- [x] `/health` endpoint
- [x] Document upload endpoint (`/upload`) for PDF, DOCX, and TXT
- [x] Document parsing with PyMuPDF and python-docx
- [x] Recursive character text splitting (chunk size 1000, overlap 200)
- [x] Batch embedding with Azure OpenAI `text-embedding-3-small`
- [x] ChromaDB `PersistentClient` storage with cosine configuration
- [x] Retrieval endpoint returning top-5 chunks with distance values
- [x] Structured JSON logging (request ID, latency, tokens)

### Phase 2 - Retrieval and Generation

- [x] Retrieval guardrail filtering (distance threshold 0.75)
- [x] Versioned system prompts (`prompts/v1_system.txt`, `prompts/v2_system.txt`)
- [x] Prompt assembly using retrieved context + user query
- [x] SSE streaming endpoint (`/chat`) using singleton `AsyncAzureOpenAI`
- [x] Inline source citations in generated responses
- [x] Token usage and cost tracking per request
- [x] Prompt injection detection via sanitizer
- [x] Retrieval evaluation logging (precision signals)
- [x] Rate limit handling with retry-after logic for 429

### Phase 3 - Frontend Experience

- [x] Next.js 16 App Router setup with TypeScript strict mode
- [x] `ChatWindow` with message history and streaming state
- [x] `FileUpload` with drag-and-drop and file validation
- [x] SSE reader (`fetch` + `ReadableStream` + `getReader()`)
- [x] `SourceCitation` component for chunk references
- [x] `TokenUsage` component for token and cost visibility
- [x] Responsive layout with Tailwind CSS
- [x] API client implementation in `frontend/lib/api.ts`
- [x] Clear loading, empty, and error states

### Phase 4 - Integration and Release Readiness

- [x] Docker Compose setup (frontend + backend + persistent volume)
- [x] GitHub Actions CI for backend tests and frontend checks
- [x] Backend unit tests for ingestion, retrieval, sanitizer, and cost tracking
- [x] Frontend lint and type checks passing
- [x] End-to-end manual test using sample documents
- [ ] Documentation completion in `docs/ARCHITECTURE.md` and `docs/DEPLOYMENT.md`
- [ ] README accuracy for quick start and API overview
- [ ] Changelog update for v0.1.0

## Technical Baselines

### Chunking Strategy

| Parameter | Value | Rationale |
| --- | --- | --- |
| Chunk size | 1000 characters | Balances context quality and retrieval granularity |
| Chunk overlap | 200 characters | Preserves context across chunk boundaries |
| Splitter | `RecursiveCharacterTextSplitter` | Better structural splits than naive fixed windows |

### Embedding and Storage

- Embedding model: `text-embedding-3-small`
- Embedding mode: batch per document, not per chunk request loops
- Vector store: ChromaDB `PersistentClient(path="./chroma_db")`
- Similarity space: cosine (`configuration={"hnsw": {"space": "cosine"}}`)
- One collection per embedding model for all documents, with the document's ID on every chunk

### Retrieval and Guardrails

- Top K: 5 chunks per query
- Distance threshold: 0.75
- Fallback behavior: return an insufficient-context response when nothing passes threshold

### Streaming Contract

- Protocol: Server-Sent Events over HTTP
- Backend: FastAPI `StreamingResponse` with async chunk forwarding
- Frontend: `fetch` + stream reader (no WebSockets)

### Security and Reliability

- Sanitizer checks for prompt injection on user input
- Configurable maximum input length (`MAX_INPUT_LENGTH`)
- No hardcoded secrets, all credentials via environment variables
- Retry-after handling for Azure OpenAI 429 responses

## Definition of Done (v0.1.0)

- [x] User can upload a PDF, DOCX, or TXT file
- [x] User can ask a question and receive a streamed answer
- [x] Every answer includes inline source citations (the app warns when a model leaves them out)
- [x] Low-confidence retrievals are filtered
- [x] Token usage and cost are displayed per response
- [x] Prompt injection attempts are detected and blocked
- [x] Backend tests pass (`python -m pytest tests/ -v`)
- [x] Frontend checks pass (`npm run lint && npx tsc --noEmit`)
- [x] Application runs via `docker-compose up --build`
- [x] Structured logs include request metadata, latency, and tokens

## Post-v0.1.0 Backlog

- [ ] Multi-document conversation support
- [ ] Conversation history persistence
- [ ] Document management UI (list, delete)
- [ ] Citation tooltip chunk previews
- [ ] Dark mode toggle
- [ ] Export conversation as Markdown
- [ ] Azure Cosmos DB for conversation storage
- [ ] Authentication and multi-user support
