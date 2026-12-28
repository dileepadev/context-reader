"""Structured logs: one JSON object per line, on stdout and in logs/app.jsonl.

Costs and retrieval results go to files of their own, so they are easy to analyse.
"""

import json
import logging
import sys
import time
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from config import Settings

logger = logging.getLogger("context_reader")
cost_logger = logging.getLogger("context_reader.cost")  # logs/cost.jsonl
retrieval_logger = logging.getLogger("context_reader.retrieval")  # logs/retrieval.jsonl

# What the current request's log line will say. Endpoints add to it with add_to_request_log().
_request_log: ContextVar[dict[str, Any] | None] = ContextVar("request_log", default=None)


def current_request_id() -> str | None:
    log = _request_log.get()
    return log["request_id"] if log else None


def add_to_request_log(**fields: Any) -> None:
    log = _request_log.get()
    if log is not None:
        log.update(fields)


class JsonFormatter(logging.Formatter):
    """Fields passed as extra={"fields": {...}} become keys of the JSON object."""

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": current_request_id(),
        }
        entry.update(getattr(record, "fields", {}))
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False, default=str)


def _file_handler(settings: Settings, filename: str) -> logging.Handler:
    handler = RotatingFileHandler(
        settings.log_dir / filename,
        maxBytes=settings.log_max_bytes,
        backupCount=3,
        encoding="utf-8",
    )
    handler.setFormatter(JsonFormatter())
    return handler


def configure_logging(settings: Settings) -> None:
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(JsonFormatter())
    handlers = [console, _file_handler(settings, "app.jsonl")]
    for name in ("context_reader", "uvicorn", "uvicorn.error"):
        target = logging.getLogger(name)
        for old in target.handlers:
            old.close()
        target.handlers = handlers if name != "uvicorn.error" else []
        target.propagate = name == "uvicorn.error"
        target.setLevel(settings.log_level)
    for data, filename in ((cost_logger, "cost.jsonl"), (retrieval_logger, "retrieval.jsonl")):
        for old in data.handlers:
            old.close()
        data.handlers = [_file_handler(settings, filename)]
        data.propagate = False
        data.setLevel(logging.INFO)  # it is data, so LOG_LEVEL doesn't turn it off
    # RequestLogMiddleware replaces the access log, which would write every question
    # to the console as part of the URL.
    access = logging.getLogger("uvicorn.access")
    access.handlers = []
    access.propagate = False


class RequestLogMiddleware:
    """Gives every request an ID, and logs it once its response has been sent in full.

    Plain ASGI instead of BaseHTTPMiddleware, so streamed answers are timed to their end.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        log: dict[str, Any] = {
            "request_id": uuid.uuid4().hex[:16],
            "endpoint": scope["path"],
            "method": scope["method"],
            "status": None,
            "latency_ms": None,
            "tokens_used": 0,
            "prompt_version": None,
            "guardrail_triggered": False,
        }
        token = _request_log.set(log)
        started = time.perf_counter()

        async def send_with_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                log["status"] = message["status"]
                header = (b"x-request-id", log["request_id"].encode())
                message["headers"] = [*message.get("headers", []), header]
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception:
            logger.exception("Unhandled error")
            if log["status"] is not None:  # too late to change the response
                raise
            await self._send_error(send_with_id)
        finally:
            log["latency_ms"] = round((time.perf_counter() - started) * 1000, 1)
            logger.info("Request", extra={"fields": log})
            _request_log.reset(token)

    @staticmethod
    async def _send_error(send: Send) -> None:
        body = {
            "error": {
                "code": "internal_error",
                "message": "Something went wrong on the server. Try again.",
                "request_id": current_request_id(),
            }
        }
        headers = [(b"content-type", b"application/json")]
        await send({"type": "http.response.start", "status": 500, "headers": headers})
        await send({"type": "http.response.body", "body": json.dumps(body).encode()})
