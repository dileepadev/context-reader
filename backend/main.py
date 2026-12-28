"""The FastAPI app: routes, shared resources and CORS."""

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ai_client import create_ai_client
from ai_types import AIClient
from config import VERSION, Settings, get_settings
from cost_tracker import record_cost
from errors import AppError, add_error_handlers
from evaluation import log_retrieval
from ingestion import ingest
from limits import BodyLimitMiddleware, file_too_large
from logging_config import (
    RequestLogMiddleware,
    add_to_request_log,
    configure_logging,
    logger,
)
from prompts import load_prompt
from retrieval import Retrieval, RetrievalResult, retrieve
from sanitizer import clean_question
from store import Document, DocumentStore
from streaming import Answer, AnswerResponse


def get_store(request: Request) -> DocumentStore:
    store: DocumentStore = request.app.state.store
    return store


def get_ai(request: Request) -> AIClient:
    ai: AIClient | None = request.app.state.ai
    if ai is None:
        missing = " and ".join(request.app.state.settings.missing_provider_settings)
        raise AppError(
            503,
            "provider_not_configured",
            f"No model provider is set up. Set {missing} in backend/.env, "
            "or AI_PROVIDER=demo to try the app offline.",
        )
    return ai


def get_question(request: Request, query: str) -> str:
    """The question from the URL, checked. Nothing else runs when it is refused."""
    return clean_question(query, request.app.state.settings.max_input_length)


Question = Annotated[str, Depends(get_question)]
Store = Annotated[DocumentStore, Depends(get_store)]
AI = Annotated[AIClient, Depends(get_ai)]


async def check_provider(ai: AIClient | None) -> str:
    if ai is None:
        return "not configured"
    try:
        await ai.check()
    except AppError as error:
        return error.code
    return "ok"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    prompt = load_prompt(settings.active_prompt_version)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings)
        app.state.settings = settings
        app.state.store = DocumentStore(settings.chroma_persist_dir, settings.embedding_model)
        # Without credentials the server still starts, and /health and every error say why.
        missing = settings.missing_provider_settings
        ai = None if missing else create_ai_client(settings)
        app.state.ai = ai
        fields = {"version": VERSION, "provider": settings.ai_provider, "missing": missing}
        logger.info("Started", extra={"fields": fields})
        yield
        if ai is not None:
            await ai.close()

    app = FastAPI(title="ContextReader", version=VERSION, lifespan=lifespan)
    add_error_handlers(app)
    # The last one added runs first: CORS headers are on every response, errors included.
    app.add_middleware(BodyLimitMiddleware, max_upload_mb=settings.max_upload_mb)
    app.add_middleware(RequestLogMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=["X-Request-ID"],
    )

    @app.get("/health")
    async def health(request: Request, store: Store) -> JSONResponse:
        """Checks what the app depends on. 503 when any of it can't be reached."""
        checks: dict[str, Any] = {}
        try:
            await store.check()
            checks["chromadb"] = "ok"
        except AppError:
            checks["chromadb"] = "unavailable"
        checks["ai_provider"] = await check_provider(request.app.state.ai)
        healthy = all(result == "ok" for result in checks.values())
        return JSONResponse(
            {"status": "ok" if healthy else "degraded", "version": VERSION, "checks": checks},
            200 if healthy else 503,
        )

    @app.get("/health/live")
    async def live() -> dict[str, str]:
        """Only says that the process is up, for container health checks."""
        return {"status": "ok"}

    @app.post("/upload", status_code=201)
    async def upload(file: UploadFile, ai: AI, store: Store, response: Response) -> Document:
        """Stores a PDF, DOCX or TXT file. 200 instead of 201 when it was already there."""
        data = await file.read()
        if len(data) > settings.max_upload_bytes:
            raise file_too_large(settings.max_upload_mb)
        result = await ingest(file.filename, data, ai, store)
        if result.embedding:
            record_cost(result.embedding)
        else:
            response.status_code = 200
        return result.document

    @app.get("/documents")
    async def documents(store: Store) -> list[Document]:
        """What has been uploaded, the newest first."""
        return await store.documents()

    async def find_sources(question: str, ai: AIClient, store: DocumentStore) -> RetrievalResult:
        return await retrieve(
            question, ai, store, top_k=settings.top_k, threshold=settings.distance_threshold
        )

    @app.get("/retrieve")
    async def search(question: Question, ai: AI, store: Store) -> Retrieval:
        """The chunks an answer to this question would be based on."""
        result = await find_sources(question, ai, store)
        record_cost(result.embedding)
        log_retrieval(question, result.retrieval, include_text=settings.log_query_text)
        add_to_request_log(guardrail_triggered=result.retrieval.guardrail_triggered)
        return result.retrieval

    @app.get("/chat", response_class=AnswerResponse)
    async def chat(question: Question, ai: AI, store: Store) -> AnswerResponse:
        """Answers a question from the documents, as Server-Sent Events (see streaming.py).

        The model has accepted the question before the response starts, so failures up to then
        have a proper status code. Later ones become an `error` event.
        """
        started = time.perf_counter()
        result = await find_sources(question, ai, store)
        answer = Answer(
            question, result, prompt, started=started, log_question=settings.log_query_text
        )
        await answer.open(ai)
        return AnswerResponse(answer)

    return app


app = create_app()
