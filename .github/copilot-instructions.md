# Copilot Instructions

## Project

**ContextReader** — a full-stack RAG (Retrieval-Augmented Generation) document chat application.

- **Stack**: Python · FastAPI · Next.js · TypeScript · Azure OpenAI · ChromaDB · Docker
- Users upload documents (PDF, DOCX, TXT) and have natural language conversations with them.
- Pipeline: ingest → chunk → embed → retrieve → generate (streamed) with inline source citations.
- Part of a 4-project AI Engineer portfolio (Project 1).

## Architecture

```text
backend/          # Python — FastAPI, ingestion, retrieval, streaming, evaluation
  prompts/        # Versioned prompt templates (v1, v2)
  tests/          # pytest unit tests
  logs/           # Structured JSON logs + cost tracking
frontend/         # Next.js 16 — TypeScript, Tailwind CSS
  app/            # App router pages
  components/     # ChatWindow, Answer, FileUpload, SourceCitation, TokenUsage
  lib/            # API client (fetch + SSE), helpers and their tests
  e2e/            # Browser tests (Playwright)
samples/          # Made-up documents
docs/             # Project-specific documentation
  ARCHITECTURE.md # System design and data flow
  DEPLOYMENT.md   # Docker, choosing a model, production
  TESTING.md      # What is tested, and results with a real model
  PROJECT_PLAN.md # Source of truth for delivery phases and task tracking
```

`docs/PROJECT_PLAN.md` is the single planning source — use it to track implementation progress.

## Tech Conventions

### Python (backend)

- Use `async` FastAPI endpoints.
- Load config via `pydantic-settings` from `.env`.
- Structured JSON logging — every request logs `request_id`, `endpoint`, `tokens_used`, `latency_ms`, `prompt_version`, `guardrail_triggered`.
- Reuse the one model client from `app.state` — never create one per request.
- Handle `429` (Rate Limit) with retry-after logic.
- Batch embedding calls — do not call the API per chunk individually.
- System prompts live in `backend/prompts/*.txt` — never hardcode prompt strings.

### TypeScript (frontend)

- Next.js 16 App Router with TypeScript strict mode.
- Use `ReadableStream` + `fetch` + `getReader()` for SSE streaming — not WebSockets.
- Tailwind CSS for styling.

### ChromaDB

- Use `PersistentClient` — not the in-memory client. Only `store.py` touches ChromaDB.
- ChromaDB returns the cosine distance here (lower = more similar). Its own default is L2, so the space is set when the collection is created.
- For cosine distance: `configuration={"hnsw": {"space": "cosine"}}` on collection creation.

### Models

- `AI_PROVIDER` chooses between `azure` (default), `openai` (any compatible server) and `demo` (offline, used by the tests).
- Generation model: `gpt-4o` or its successor via `AZURE_OPENAI_DEPLOYMENT_NAME`. Azure retires `gpt-4o` between January and April 2027.
- Embedding model: `text-embedding-3-small` via `AZURE_OPENAI_EMBEDDING_DEPLOYMENT`.
- Send `max_completion_tokens`, not `max_tokens`, and `temperature` only when it is set. Newer models reject the others.

## Git Conventions

- **Commit messages**: Follow [COMMIT_MESSAGE_GUIDELINES.md](../COMMIT_MESSAGE_GUIDELINES.md) — format: `<type>(<scope>): <short message> (refs #<issue>)`.
- **Branch names**: Follow [BRANCH_NAMING_GUIDELINES.md](../BRANCH_NAMING_GUIDELINES.md) — format: `<type>/<issue>-<slug>`.
- **PR titles**: Follow [PULL_REQUEST_GUIDELINES.md](../PULL_REQUEST_GUIDELINES.md) — format: `<type>(<scope>): <message> (fixes #<issue>)`.
- **Changelog**: Follow [CHANGELOG.md](../CHANGELOG.md) — Added, Changed, Fixed, Removed.
- **Versioning**: Follow [VERSIONING.md](../VERSIONING.md) — SemVer.

## Key Rules

- Do not hardcode secrets — use environment variables via `.env`.
- Do not commit `.env`, `__pycache__/`, `node_modules/`, `.pytest_cache/`, `chroma_db/`.
- Update `CHANGELOG.md` when making notable changes.
- Report security vulnerabilities to `contact@dileepa.dev` per [SECURITY.md](../SECURITY.md).

## Tracking Progress

When completing any work that corresponds to a checklist item in `docs/PROJECT_PLAN.md`:

1. Verify the implementation works and relevant tests pass.
2. Mark the item as done in `docs/PROJECT_PLAN.md`: `- [ ]` → `- [x]`.
3. Include that checklist update in the same commit as the code change.

Only mark `[x]` when the item is fully implemented, tested, and committed.
