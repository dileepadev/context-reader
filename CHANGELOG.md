# Changelog

All notable changes to this project are documented in this file.

Changes are organized into the following categories:

- **Added:** New features or functionality introduced to the project.
- **Changed:** Modifications to existing functionality that do not add new features.
- **Fixed:** Bug fixes that resolve issues or correct unintended behavior.
- **Removed:** Features or components that have been removed from the project.

## [Unreleased]

- Changes for the next release are available in development branches.

## [v0.1.0] - 2026-12-31

### Added - v0.1.0

- Issue templates for plans and tasks, one naming convention for branches, commits and pull requests, and markdownlint in CI (#3)
- FastAPI backend with settings from `.env`, JSON logs with a request ID on every request, `GET /health` and `GET /health/live`, and CI for lint, types and tests (#4)
- One shared model client for embeddings and streamed chat: Azure OpenAI by default, any OpenAI-compatible server, or an offline demo that needs no account; rate limits wait for `retry-after` (#5)
- `POST /upload` for PDF, DOCX and TXT files, split into overlapping chunks that know their page, embedded together and stored in ChromaDB; `GET /documents` lists them (#6)
- `GET /retrieve` finds the 5 closest chunks to a question and drops those too far away to support an answer (`SIMILARITY_THRESHOLD`) (#7)
- Questions are checked first: empty, too long (`MAX_INPUT_LENGTH`) and the common prompt injection attacks are refused, also when hidden with invisible or lookalike characters (#9)
- Tokens and estimated cost of every request in `logs/cost.jsonl`, and retrieval signals in `logs/retrieval.jsonl`; the text of questions is only logged with `LOG_QUERY_TEXT` (#10)
- `GET /chat` streams an answer as Server-Sent Events with its sources, checked `[Chunk N]` citations, tokens and cost; without a good source it says so instead of asking the model (#11)
- Next.js 16 web app with strict TypeScript, Tailwind CSS and security headers, a typed client that reads streamed answers, and a CI job for it (#13)
- Chat interface: drop or pick files, watch the answer being written, stop it, open the passage behind each citation, and see tokens, cost and time; works on phones and follows the system's dark mode (#14)
- Docker Compose runs the whole app with one command, as a non-root user, and keeps documents in a volume; `ENV_FILE=demo.env` starts it without an account (#16)
- Sample documents, browser tests on a desktop and a phone screen with accessibility checks, and `docs/TESTING.md` with the results of a run with a real model (#17)
- README, architecture and deployment guides that describe the app as it was built, including its limits and what to add before other people use it (#18)

<!-- e.g., -->
<!-- Unreleased -->
<!-- v2.0.0 -->
<!-- v1.1.0 -->
<!-- v1.0.0 -->
<!-- v0.0.1 -->

[Unreleased]: https://github.com/dileepadev/context-reader/branches
[v0.1.0]: https://github.com/dileepadev/context-reader/releases/tag/v0.1.0
