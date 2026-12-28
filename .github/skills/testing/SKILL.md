---
name: testing
description: "Write or update tests for the ContextReader project. Covers pytest for the backend, node:test for frontend helpers, and Playwright for the whole app in a browser. Use when adding tests, fixing test failures, or improving coverage."
argument-hint: "Describe what to test (e.g., 'add tests for guardrail threshold logic')"
---

# Testing

## When to Use

- Writing tests for new or changed behavior
- Fixing failing tests
- Running all checks before a pull request

## Which Kind of Test

| What changed | Test | Command |
| --- | --- | --- |
| Backend logic or an endpoint | `backend/tests/test_<module>.py` | `cd backend && python -m pytest tests/ -v` |
| A helper in `frontend/lib/` | `frontend/lib/*.test.ts` | `cd frontend && npm test` |
| Something people see or click | `frontend/e2e/*.spec.ts` | `cd frontend && npm run e2e` |
| Docker or Compose | `scripts/smoke-test.sh` | See the deployment skill |

Also run `ruff check . && ruff format --check . && mypy` in `backend/`, and `npm run lint && npx tsc --noEmit` in `frontend/`.
CI requires a backend coverage of 90%.

## Rules

- No test may need an account, a key or the internet.
- Use the demo provider (`AI_PROVIDER=demo`) instead of mocking the model. It is the default in `tests/conftest.py`.
- For retries, provider errors and broken streams, use a fake HTTP server through `create_ai_client(settings, http_client)`, as in `tests/test_ai_client.py`. The `openai` package uses `httpx2`, not `httpx`.
- Each test gets its own ChromaDB folder from `tmp_path`. Don't mock ChromaDB.
- `tests/samples.py` builds PDF and DOCX files in memory.
- Browser tests share one document store. Upload what a test needs, and don't expect the list to be empty.
- In browser tests, find elements by role, label or text, as a person would.

## Cases That Matter

- **Ingestion:** page numbers, overlap, damaged, locked and empty files, the same file twice, a failure half-way
- **Guardrail:** just below, exactly at and just above the threshold; nothing left; no documents
- **Sanitizer:** hidden and lookalike characters, harmless questions that look similar, and speed with long input
- **Streaming:** an error before and after the first word, a reader who leaves, an answer that is cut off
- **Citations:** numbers without a source, several in one bracket, none at all
- **Cost:** a model without a price, a provider that doesn't report tokens
