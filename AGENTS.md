# Agent Instructions

This file provides instructions for AI coding agents (GitHub Copilot agent mode, etc.) working in this repository.

## Repository Summary

**ContextReader** is a full-stack RAG (Retrieval-Augmented Generation) document chat application.
Users upload documents (PDF, DOCX, TXT) and have natural language conversations with them.
Pipeline: ingest → chunk → embed → retrieve → generate (streamed) with inline source citations.

- **Backend**: Python, FastAPI, ChromaDB, Azure OpenAI (or a compatible server, or the offline demo)
- **Frontend**: Next.js 16, TypeScript, Tailwind CSS
- **Infra**: Docker Compose, GitHub Actions CI

## Validated Commands

```bash
# Backend: tests, lint, types
cd backend && python -m pytest tests/ -v
cd backend && ruff check . && ruff format --check . && mypy

# Frontend: lint, types, unit tests
cd frontend && npm run lint && npx tsc --noEmit && npm test

# Browser tests (once: npx playwright install chromium)
cd frontend && npm run e2e

# The whole app, offline and without an account
ENV_FILE=demo.env docker compose up --build

# Check the running app
./scripts/smoke-test.sh
```

None of them needs an account. All commands must pass before opening a pull request.

## Project Structure

```text
backend/
  main.py              # Routes, shared resources, CORS
  config.py            # Settings from .env
  ingestion.py         # Parsing, chunking, embedding
  store.py             # Everything that touches ChromaDB
  retrieval.py         # Search + guardrail logic
  sanitizer.py         # Question checks, prompt injection detection
  streaming.py         # SSE answer, citations
  ai_client.py         # Azure OpenAI and compatible servers
  demo_client.py       # Offline demo provider, used by the tests
  evaluation.py        # Retrieval signals per question
  cost_tracker.py      # Token usage + cost per request, price list
  logging_config.py    # JSON logs, request IDs
  prompts/             # Versioned prompt templates
  tests/               # pytest
frontend/
  app/                 # Next.js App Router pages
  components/          # ChatWindow, Answer, FileUpload, SourceCitation, TokenUsage, ...
  lib/                 # API client, SSE reader, helpers and their tests
  e2e/                 # Browser tests (Playwright)
samples/               # Made-up documents, written by make_samples.py
scripts/smoke-test.sh  # Checks a running Docker stack
docs/
  ARCHITECTURE.md      # System design, data flow, and design decisions
  DEPLOYMENT.md        # Docker, choosing a model, backups, production
  TESTING.md           # What is tested, and results with a real model
  PROJECT_PLAN.md      # Delivery phases, detailed checklist, and release gate
```

Refer to `docs/PROJECT_PLAN.md` for the current implementation plan and progress tracking.

## Adding Backend Code

- New endpoints go in `backend/main.py`.
- New pipeline logic goes in the appropriate module (`ingestion.py`, `retrieval.py`, `streaming.py`). Only `store.py` talks to ChromaDB, and only `ai_client.py` to a model provider.
- Tests go in `backend/tests/test_<module>.py`.
- Use `async` for all FastAPI endpoints.
- Load config via `pydantic-settings` from `.env`.
- Prompts live in `backend/prompts/*.txt` — never hardcode prompt strings. A released version is never edited: add a new one.
- Raise `AppError` for errors people should see. Say what they can do about it.

## Adding Frontend Code

- Pages go in `frontend/app/`.
- Reusable components go in `frontend/components/`.
- API client logic goes in `frontend/lib/api.ts`.
- Show model output and document text as plain text, never as HTML.
- Use `ReadableStream` + `fetch` + `getReader()` for SSE streaming — not WebSockets.

## Key Constraints

- Do not hardcode secrets — use environment variables via `.env`.
- Do not commit `.env`, `__pycache__/`, `node_modules/`, `.pytest_cache/`, `chroma_db/`.
- Reuse the one model client from `app.state` — never create one per request.
- Batch embedding calls — do not call the API per chunk individually.
- ChromaDB: use `PersistentClient` with cosine distance — not the in-memory client.
- Don't log questions, answers or document text.
- Update `CHANGELOG.md` when making notable changes.
- Follow conventions in `.github/copilot-instructions.md` for git, coding, and documentation standards.

## Tracking Progress

After completing any task that corresponds to a checklist item in `docs/PROJECT_PLAN.md`:

1. Confirm the implementation works and tests pass.
2. Open `docs/PROJECT_PLAN.md` and mark the item done: `- [ ]` → `- [x]`.
3. Include the checklist update in the same commit as the implementation.

Do not mark an item `[x]` unless it is fully implemented, tested, and committed.

## Workflow for Every Task

1. Start from a GitHub issue with acceptance criteria. The plan is [#1](https://github.com/dileepadev/context-reader/issues/1).
2. Work on a branch named `<type>/<issue>-<slug>`, for example `feat/7-retrieval`.
3. Commit with `<type>(<scope>): <short message> (refs #<issue>)`.
4. Open a pull request with a title in the same format, `Closes #<issue>` in the body and the template filled in.

Verify and tick every item in the pull request checklist except the last. Tick an item only after checking it, and say why when it doesn't apply.
The last item ("I can explain every line") is the maintainer's; never tick it.

Never tag, publish or merge a release unless the maintainer asks for it.

## Markdown

Every Markdown file must pass markdownlint with the repository's `.markdownlint.jsonc`:

```bash
npx markdownlint-cli2 "**/*.md" "#**/node_modules" "#**/.venv"
```

Fix the content instead of turning rules off.
