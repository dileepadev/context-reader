"""Refuses requests that are too large before their body is read."""

from fastapi.responses import JSONResponse
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from errors import AppError, error_body

FORM_OVERHEAD = 10_000  # what a multipart form adds around the file


def file_too_large(max_upload_mb: int) -> AppError:
    return AppError(413, "file_too_large", f"This file is larger than {max_upload_mb} MB.")


class BodyLimitMiddleware:
    """Without it, the whole upload would be on the disk before its size could be checked.

    The server closes connections that send more than their Content-Length, so checking that
    header is enough. Every browser and HTTP client sends it for a file upload.
    """

    def __init__(self, app: ASGIApp, max_upload_mb: int) -> None:
        self.app = app
        self.max_upload_mb = max_upload_mb

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] == "POST":
            length = Headers(scope=scope).get("content-length", "")
            response = None
            if not length.isdigit():
                message = "The request must have a Content-Length header."
                response = JSONResponse(error_body("length_required", message), 411)
            elif int(length) > self.max_upload_mb * 1_000_000 + FORM_OVERHEAD:
                error = file_too_large(self.max_upload_mb)
                response = JSONResponse(error_body(error.code, error.message), error.status)
            if response is not None:
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
