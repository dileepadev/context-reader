"""The FastAPI app: routes, shared resources and CORS."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import VERSION, Settings, get_settings
from errors import add_error_handlers
from logging_config import RequestLogMiddleware, configure_logging, logger
from store import DocumentStore


def get_store(request: Request) -> DocumentStore:
    store: DocumentStore = request.app.state.store
    return store


Store = Annotated[DocumentStore, Depends(get_store)]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings)
        app.state.store = DocumentStore(settings.chroma_persist_dir)
        logger.info("Started", extra={"fields": {"version": VERSION}})
        yield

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
    async def health(store: Store) -> JSONResponse:
        """Checks what the app depends on. 503 when any of it can't be reached."""
        checks: dict[str, Any] = {}
        try:
            await store.check()
            checks["chromadb"] = "ok"
        except Exception:
            logger.exception("ChromaDB health check failed")
            checks["chromadb"] = "unavailable"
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
