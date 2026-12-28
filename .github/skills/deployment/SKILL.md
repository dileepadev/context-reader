---
name: deployment
description: "Change or debug Docker, Docker Compose, CI, environment files, or deployment verification for the ContextReader project. Use when editing Dockerfiles, docker-compose.yml, GitHub Actions workflows, or .env.example files."
argument-hint: "Describe the deployment task (e.g., 'add a setting to the backend container')"
---

# Deployment

## When to Use

- Changing Docker Compose or a Dockerfile
- Changing the CI workflow
- Adding a setting
- Checking that the whole app works

The files themselves are the reference; don't copy them into documents.

| File | What it does |
| --- | --- |
| `docker-compose.yml` | Starts both services. Settings come from `backend/.env`, or from the file in `backend/` that `ENV_FILE` names |
| `backend/Dockerfile` | Python 3.12, two stages, user `app` (10001), data in `/data` |
| `frontend/Dockerfile` | Node 26, standalone Next.js build, user `node` |
| `backend/.dockerignore` | An allow-list: a new kind of file has to be added |
| `backend/demo.env` | Starts the app offline, without an account |
| `scripts/smoke-test.sh` | Checks a running stack from the outside |
| `.github/workflows/ci.yml` | Markdown, backend, frontend, browser and Docker jobs |

## Key Rules

- Documents live in the `chroma_data` volume. Never store them in the container.
- Never copy a `.env` file into an image.
- Ports only listen on `127.0.0.1`, because the app has no sign-in.
- Containers don't run as root, and the backend's file system is read-only except for `/data` and `/tmp`.
- The backend runs as one process. ChromaDB's folder can't be shared.
- The health check of the container uses `/health/live`. `/health` also asks the model provider.
- `NEXT_PUBLIC_API_URL` is built into the web app, so it is a build argument.
- Don't pass a setting on from the shell in `environment:` without a value. When the shell has none, Compose drops the value from the `.env` file.

## Adding a Setting

1. Add a typed field to `Settings` in `backend/config.py`.
2. Explain it in `backend/.env.example`.
3. Add it to the table in `README.md`.

## GitHub Actions

- Pin actions to a commit SHA, with the version in a comment. Dependabot updates both.
- Every job has `timeout-minutes`, and the workflow only has `contents: read`.
- CI needs no secrets: everything runs with `AI_PROVIDER=demo` or a fake server.

## Verification

```bash
ENV_FILE=demo.env docker compose up --build --detach --wait
./scripts/smoke-test.sh
docker compose down
```

`docker compose down --volumes` also deletes all documents.
