---
description: "Use when writing or editing Docker, docker-compose, CI/CD, or deployment configuration. Covers container patterns, GitHub Actions workflow, and environment setup."
applyTo: "**/Dockerfile,docker-compose.yml,.github/workflows/**"
---

# DevOps Standards

## Docker

- Separate Dockerfiles for backend (`backend/Dockerfile`) and frontend (`frontend/Dockerfile`).
- Use multi-stage builds to minimize image size.
- Do not copy `.env`, `__pycache__/`, `node_modules/`, `chroma_db/` into images.
- `docker-compose.yml` must start the full stack with one command.
- Keep ChromaDB's data in a named volume.
- Don't run containers as root, and only publish ports on `127.0.0.1`: the app has no sign-in.

## GitHub Actions CI

- Jobs: Markdown, backend (Ruff, mypy, pytest), frontend (ESLint, Prettier, TypeScript, tests, build), browser tests, Docker build with a smoke test.
- Pin actions to a commit SHA, with the version in a comment.
- Run on every push and pull request to `main`.
- Fail fast on lint or test failures.
- Cache `pip` and `npm` dependencies between runs.

## Environment

- All secrets via environment variables — never hardcode.
- Provide `backend/.env.example` and `frontend/.env.example` with all required variables (no real values).
- `/health` checks ChromaDB and the model provider. Container health checks use `/health/live`.

## Verification

- After `ENV_FILE=demo.env docker compose up --build`, run `./scripts/smoke-test.sh`.
- CI must run `python -m pytest tests/ -v` and `npm run lint && npx tsc --noEmit` before merging.
