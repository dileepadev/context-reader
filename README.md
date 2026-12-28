# ContextReader

**Chat with your documents using AI-powered Retrieval-Augmented Generation.**

[Quick Start](#quick-start) · [Architecture](#architecture) · [API Reference](#api-reference) · [Deployment](#deployment) · [Contributing](CONTRIBUTING.md)

## Overview

ContextReader is a full-stack **Retrieval-Augmented Generation (RAG)** application that lets users upload documents (PDF, DOCX, TXT) and have natural language conversations with their content.
Every answer is grounded in your documents with **inline source citations**, so you always know where the information comes from.

![ContextReader in dark mode: a question about a staff handbook, answered with a numbered source that opens the page it comes from](docs/assets/chat-dark.png)

The app follows your system's setting. It also has a [light mode](docs/assets/chat.png).

### Key Features

- **PDF, Word and text files** — Drop them on the page. PDF passages keep their page number, and Word tables are read too.
- **Answers with sources** — Every number in an answer opens the passage it is based on.
- **Streamed answers** — They appear while they are written (Server-Sent Events) and can be stopped.
- **Retrieval guardrail** — Passages that are too far from the question are dropped. When none is left, the app says so instead of asking the model.
- **Prompt injection checks** — Questions that try to change the instructions are refused, and document text is kept apart from the instructions.
- **Tokens and cost** — Shown for every answer and logged.
- **Versioned prompts** — Plain text files. Every answer and log line says which version was used.
- **Structured logs** — JSON lines with request ID, latency, tokens and guardrail events. The text of questions is not logged.
- **Your choice of model** — Azure OpenAI, any server with an OpenAI-compatible API (such as Ollama), or an offline demo that needs no account.

> **There is no sign-in.** Everyone who can reach the app can read all its documents and spend your tokens. Run it on your own computer or behind something that checks who is asking.

## Architecture

```mermaid
%%{init: {'theme': 'dark'}}%%
flowchart LR
    subgraph Frontend["Frontend (Next.js 16)"]
        UI[Chat UI] --> Upload[File Upload]
        UI --> Stream[SSE Stream Reader]
        UI --> Citations[Source Citations]
        UI --> Tokens[Token Usage Display]
    end

    subgraph Backend["Backend (FastAPI)"]
        API[REST API] --> Ingest[Ingestion Pipeline]
        API --> Retrieve[Retrieval Engine]
        API --> SSE[SSE Streaming]
        Ingest --> Parse[Document Parser]
        Parse --> Chunk[Chunker]
        Chunk --> Embed[Embedder]
        Retrieve --> Guard[Guardrail Filter]
        Retrieve --> Prompt[Prompt Assembly]
        SSE --> Gen[Answer Generation]
        API --> Sanitize[Input Sanitizer]
        API --> Cost[Cost Tracker]
    end

    subgraph Storage
        ChromaDB[(ChromaDB)]
    end

    subgraph Azure["Azure OpenAI or compatible"]
        EmbedAPI[Embedding model]
        GenAPI[Chat model]
    end

    Upload -->|POST /upload| API
    Stream -->|GET /chat SSE| API
    Embed --> EmbedAPI
    Embed --> ChromaDB
    Retrieve --> ChromaDB
    Gen --> GenAPI
```

### Pipeline Flow

```text
Upload → Parse (PyMuPDF / python-docx) → Chunk (1000 chars, 200 overlap)
→ Embed (text-embedding-3-small) → Store (ChromaDB)
→ Question → Injection check → Retrieve top 5 → Guardrail (cosine distance ≤ 0.75)
→ Stream the answer → Check citations
```

## Tech Stack

| Layer | Technology | Purpose |
| --- | --- | --- |
| **Frontend** | Next.js 16, TypeScript, Tailwind CSS | App Router, SSE streaming, responsive UI |
| **Backend** | Python 3.11+, FastAPI | Async REST API, document pipeline |
| **Embeddings** | Azure OpenAI `text-embedding-3-small` | Document and query embedding |
| **Generation** | Azure OpenAI `gpt-4o` or its successors | Streamed answer generation |
| **Vector Store** | ChromaDB (persistent) | Similarity search and retrieval |
| **Containerization** | Docker, Docker Compose | The whole app with one command |

## Project Structure

```text
context-reader/
├── backend/
│   ├── main.py            # FastAPI app and routes
│   ├── config.py          # Settings from .env
│   ├── ingestion.py       # Parse, split, embed, store
│   ├── store.py           # Everything that touches ChromaDB
│   ├── retrieval.py       # Search and guardrail
│   ├── sanitizer.py       # Prompt injection checks
│   ├── streaming.py       # The answer as Server-Sent Events, citations
│   ├── ai_client.py       # Azure OpenAI and compatible servers, with retries
│   ├── demo_client.py     # The offline demo provider
│   ├── cost_tracker.py    # Tokens and cost per request
│   ├── evaluation.py      # Retrieval signals per question
│   ├── logging_config.py  # JSON logs and request IDs
│   ├── prompts/           # Versioned prompt templates
│   └── tests/
├── frontend/
│   ├── app/               # Next.js App Router
│   ├── components/        # ChatWindow, FileUpload, SourceCitation, TokenUsage, ...
│   ├── lib/               # API client, stream reader, helpers and their tests
│   └── e2e/               # Browser tests (Playwright)
├── samples/               # Made-up documents to try the app with
├── scripts/smoke-test.sh  # Checks a running Docker stack
├── docs/
└── docker-compose.yml
```

## Quick Start

### Try It Without an Account

You need [Docker][docker].

```bash
git clone https://github.com/dileepadev/context-reader.git
cd context-reader
ENV_FILE=demo.env docker compose up --build
```

Open <http://localhost:3000>, add a file from [`samples/`](samples) and ask something, for example "How many days of paid holiday do full-time staff get?".

The demo is not a language model.
It finds shared words and quotes the best matching sentences, which is enough to see how everything works.

### Use Azure OpenAI

You need an [Azure OpenAI][azure-openai] resource with a chat model and an embedding model deployed.

```bash
cp backend/.env.example backend/.env
```

Edit `backend/.env`:

```env
AZURE_OPENAI_API_KEY=your-api-key
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-3-small
```

```bash
docker compose up --build
```

- **Web app:** <http://localhost:3000>
- **API:** <http://localhost:8000>
- **API docs:** <http://localhost:8000/docs>

`curl http://localhost:8000/health` says whether the vector store and the model provider can be reached.

Azure retires the `gpt-4o` versions between January and April 2027.
See [Choosing a model](docs/DEPLOYMENT.md#choosing-a-model) for that, and for using Ollama or another server.

### Run Without Docker

You need [Python 3.11+][python] and [Node.js 22.18+][node].

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # then edit it
uvicorn main:app --reload --port 8000
```

In a second terminal:

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

## API Reference

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/upload` | Add a PDF, DOCX or TXT file. `201`, or `200` when it was already there |
| `GET` | `/documents` | List the documents, the newest first |
| `GET` | `/chat?query=…` | Ask a question; the answer is streamed |
| `GET` | `/retrieve?query=…` | Only the passages and their distances, to tune the guardrail |
| `GET` | `/health` | Checks the vector store and the model provider. `503` when one fails |
| `GET` | `/health/live` | Only says that the server is up |

### Upload a Document

```bash
curl -F "file=@samples/staff-handbook.pdf" http://localhost:8000/upload
```

### Ask a Question

```bash
curl -N "http://localhost:8000/chat?query=What+may+a+hotel+cost"
```

The answer is a stream of [Server-Sent Events][sse]:

| Event | Data |
| --- | --- |
| `sources` | The passages the answer is based on: number, text, file, page and distance |
| `token` | A piece of the answer in `text` |
| `done` | `citations`, `usage` (tokens and cost), `truncated`, `guardrail_triggered`, `model`, `prompt_version`, `latency_ms`, `request_id` |
| `error` | `code`, `message` and `request_id`, instead of `done` |

### Errors

Errors before a stream starts have a status code and this body:

```json
{"error": {"code": "unsupported_file", "message": "Only PDF, DOCX and TXT files are supported.", "request_id": "1aab80cb9e894589"}}
```

The request ID is also in the `X-Request-ID` header and on every log line of that request.

## Settings

The backend reads `backend/.env`; [`backend/.env.example`](backend/.env.example) explains every setting.

| Variable | Default | Description |
| --- | --- | --- |
| `AI_PROVIDER` | `azure` | `azure`, `openai` (any compatible server) or `demo` |
| `AZURE_OPENAI_API_KEY` | | Required for `azure` |
| `AZURE_OPENAI_ENDPOINT` | | Required for `azure` |
| `AZURE_OPENAI_DEPLOYMENT_NAME` | `gpt-4o` | Your chat deployment |
| `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | `text-embedding-3-small` | Your embedding deployment |
| `AZURE_OPENAI_API_VERSION` | `2024-10-21` | Older versions can't report the tokens of a streamed answer |
| `OPENAI_API_KEY` | | For `openai`; local servers don't need one |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | For `openai` |
| `OPENAI_CHAT_MODEL` | | Required for `openai` |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | For `openai` |
| `MAX_OUTPUT_TOKENS` | `2048` | Longest answer |
| `TEMPERATURE` | | Only sent when set, because some models reject it |
| `SIMILARITY_THRESHOLD` | `0.75` | Largest cosine distance a passage may have (`0.9` for `demo`) |
| `TOP_K` | `5` | Passages per question |
| `ACTIVE_PROMPT_VERSION` | `v2` | Prompt in `backend/prompts/`; `v1` doesn't ask for citations |
| `MAX_INPUT_LENGTH` | `1000` | Longest question, in characters |
| `MAX_UPLOAD_MB` | `20` | Largest file |
| `CHROMA_PERSIST_DIR` | `./chroma_db` | Where documents are kept |
| `LOG_DIR` | `./logs` | Where logs are kept |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |
| `LOG_QUERY_TEXT` | `false` | Write the text of questions to `logs/retrieval.jsonl` |
| `CORS_ORIGINS` | `http://localhost:3000` | The web app's address; several with commas |

The frontend has one setting, `NEXT_PUBLIC_API_URL`: where the browser reaches the backend.
It is built into the app, so a change needs a new build.

## Testing

```bash
# Backend: tests, lint and types
cd backend
pip install -r requirements-dev.txt
python -m pytest tests/ -v
ruff check . && ruff format --check . && mypy
```

```bash
# Frontend: lint, types and unit tests
cd frontend
npm run lint && npx tsc --noEmit && npm test
```

```bash
# Browser tests on a desktop and a phone screen, against the demo provider
cd frontend
npx playwright install chromium
npm run e2e
```

None of them needs an account or costs anything.
[docs/TESTING.md](docs/TESTING.md) says what they cover, and how the app did with a real model.

## Deployment

See [DEPLOYMENT.md](docs/DEPLOYMENT.md) for Docker, choosing a model, backups, and what to add before other people use it.

## Project Documentation

| Document | Description |
| --- | --- |
| [docs/README.md](docs/README.md) | Documentation index and recommended reading order |
| [PROJECT_PLAN.md](docs/PROJECT_PLAN.md) | Delivery phases, detailed checklist, release gate, and backlog |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design and technical decisions |
| [DEPLOYMENT.md](docs/DEPLOYMENT.md) | Deployment and environment setup |
| [TESTING.md](docs/TESTING.md) | What is tested, and results with a real model |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to contribute |
| [CHANGELOG.md](CHANGELOG.md) | Release history |
| [BRANCH_NAMING_GUIDELINES.md](BRANCH_NAMING_GUIDELINES.md) | Branch naming conventions |
| [COMMIT_MESSAGE_GUIDELINES.md](COMMIT_MESSAGE_GUIDELINES.md) | Commit message conventions |
| [PULL_REQUEST_GUIDELINES.md](PULL_REQUEST_GUIDELINES.md) | Pull request structure and review checklist |
| [ISSUE_TEMPLATE](.github/ISSUE_TEMPLATE) | Standardized issue templates for bugs, docs, and feature requests |
| [PULL_REQUEST_TEMPLATE.md](.github/PULL_REQUEST_TEMPLATE.md) | Default pull request template used on GitHub |
| [SECURITY.md](SECURITY.md) | Security policy |
| [VERSIONING.md](VERSIONING.md) | Versioning strategy |
| [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) | Community guidelines |
| [AGENTS.md](AGENTS.md) | Agent workflow and repository-specific coding instructions |

## License

This project is licensed under the [MIT License](LICENSE).

It reads PDF files with [PyMuPDF][pymupdf], which is licensed under the AGPL or a commercial licence.
If you distribute this app, or let others use it over a network, check what that means for you.

## Contact

Dileepa Bandara

- Email: [contact@dileepa.dev](mailto:contact@dileepa.dev)
- GitHub: [@dileepadev](https://github.com/dileepadev)

[python]: https://www.python.org/downloads/
[node]: https://nodejs.org/
[docker]: https://docs.docker.com/get-docker/
[azure-openai]: https://learn.microsoft.com/azure/ai-services/openai/
[sse]: https://developer.mozilla.org/docs/Web/API/Server-sent_events/Using_server-sent_events
[pymupdf]: https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright
