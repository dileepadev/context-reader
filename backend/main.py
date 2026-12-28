"""The FastAPI app: routes, shared resources and CORS."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ai_client import create_ai_client
from ai_types import AIClient
from config import VERSION, Settings, get_settings
from errors import AppError, add_error_handlers
from logging_config import RequestLogMiddleware, configure_logging, logger
from store import DocumentStore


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

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings)
        app.state.settings = settings
        app.state.store = DocumentStore(settings.chroma_persist_dir)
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
        except Exception:
            logger.exception("ChromaDB health check failed")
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

    return app


app = create_app()
