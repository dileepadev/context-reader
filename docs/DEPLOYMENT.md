# Deployment

This guide covers running ContextReader with Docker or directly, choosing a model, and what to add before other people use it.

## Docker Compose (Recommended)

You need [Docker][docker] with Compose 2.24 or newer.

```bash
cp backend/.env.example backend/.env    # then edit it, see "Choosing a Model"
docker compose up --build
```

To try the app without an account:

```bash
ENV_FILE=demo.env docker compose up --build
```

| Service | URL | Description |
| --- | --- | --- |
| Frontend | <http://localhost:3000> | The web app |
| Backend | <http://localhost:8000> | The API |
| API docs | <http://localhost:8000/docs> | Swagger UI |

`docker compose down` stops the app and keeps the data.

Both ports only accept connections from the same computer.
Neither container runs as root, and the backend can only write to its data and to `/tmp`.

To check a running stack from the outside (this uploads a small text file):

```bash
./scripts/smoke-test.sh
```

## Choosing a Model

`AI_PROVIDER` in `backend/.env` decides where the models run.

### Azure OpenAI

1. Create an **Azure OpenAI** resource in the [Azure Portal](https://portal.azure.com/).
2. Deploy a chat model and an embedding model.
3. Copy the endpoint and a key from the resource into `backend/.env`:

```env
AI_PROVIDER=azure
AZURE_OPENAI_API_KEY=your-api-key
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-3-small
AZURE_OPENAI_API_VERSION=2024-10-21
```

The two deployment names are the ones you chose in Azure. They don't have to match the names of the models.
Older API versions can't report the tokens of a streamed answer.

**Azure retires `gpt-4o`.**
Version `2024-05-13` goes on 14 January 2027, `2024-08-06` and `2024-11-20` on 14 April 2027.
For a new deployment choose one of the [replacements Azure lists][retirements], such as `gpt-5.1`.
Only the deployment name changes.
Leave `TEMPERATURE` empty for models that reject it.

### OpenAI, Ollama and Other Compatible Servers

```env
AI_PROVIDER=openai
OPENAI_API_KEY=your-api-key
OPENAI_CHAT_MODEL=gpt-4o
```

With [Ollama](https://ollama.com/) nothing leaves your computer.
It needs an embedding model too, for example `ollama pull bge-m3`:

```env
AI_PROVIDER=openai
OPENAI_BASE_URL=http://localhost:11434/v1
OPENAI_CHAT_MODEL=qwen3:4b-instruct
OPENAI_EMBEDDING_MODEL=bge-m3
```

In Docker, use `http://host.docker.internal:11434/v1`.
On Linux, Ollama then also has to listen on Docker's network (`OLLAMA_HOST`), not only on `127.0.0.1`.

### Tuning the Guardrail

`SIMILARITY_THRESHOLD` is the largest cosine distance a passage may have.
The right value depends on the embedding model and the documents, and `0.75` is only a starting point.

```bash
curl "http://localhost:8000/retrieve?query=What+may+a+hotel+cost"
```

Ask a few questions your documents answer and a few they don't, compare `best_distance`, and choose a value in between.
`logs/retrieval.jsonl` has the same numbers for every question that was asked.

## Without Docker

You need [Python 3.11+](https://www.python.org/downloads/) and [Node.js 22.18+](https://nodejs.org/).

```bash
cd backend
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # then edit it
uvicorn main:app --reload --port 8000
```

In a second terminal:

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

`curl http://localhost:8000/health` answers with `503` and names the part that doesn't work when something is missing.

For a production build of the web app, use `npm run build` and `npm run start`.

## Data and Backups

| What | Docker | Without Docker |
| --- | --- | --- |
| Documents | Volume `chroma_data` | `backend/chroma_db/` |
| Logs | Volume `logs` | `backend/logs/` |

The store contains the full text of all documents.
The original files are not kept.

To back it up, stop the backend first:

```bash
docker compose stop backend
docker compose cp backend:/data/chroma ./chroma-backup
docker compose start backend
```

To start over, `docker compose down --volumes` deletes **all documents and logs**.

Log files are not rotated or deleted by the app.
They don't contain questions or answers unless `LOG_QUERY_TEXT=true`.

## Before Other People Use It

ContextReader has no sign-in, and is made for one person or a trusted group.
Before you put it on a network:

- **Add sign-in** in front of both the frontend and the backend, for example with a reverse proxy.
  Otherwise anyone can read all documents and spend your tokens.
- **Use HTTPS**, and set the addresses that people use:
  `CORS_ORIGINS=https://reader.example.com` in `backend/.env`, and
  `NEXT_PUBLIC_API_URL=https://reader-api.example.com docker compose up --build` for the web app.
- **Limit requests** in the proxy, and set a budget at the model provider. The app has no rate limit of its own.
- **Don't buffer `/chat`** in the proxy, or answers arrive in one piece.
  The backend sends `X-Accel-Buffering: no`, which nginx understands.
- **Keep query strings out of access logs.** Questions are part of the URL of `/chat`.
- **Run one backend process.** ChromaDB's folder can't be shared, so don't add workers or replicas.
- **Check the licence of PyMuPDF** (AGPL or commercial). It can matter when others use the app over a network.

`/health/live` is for restarting a container that hangs.
`/health` also asks the model provider, so use it for monitoring, not for restarts.

[docker]: https://docs.docker.com/get-docker/
[retirements]: https://learn.microsoft.com/azure/ai-services/openai/concepts/model-retirements
