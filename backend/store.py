"""The vector store: everything that touches ChromaDB.

ChromaDB's client is synchronous, so calls run in a thread to keep the server responsive.
"""

import asyncio
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar

import chromadb
from chromadb.config import Settings as ChromaSettings

from errors import AppError
from logging_config import logger

T = TypeVar("T")


@dataclass(frozen=True)
class Chunk:
    text: str
    index: int  # position in the document, from 0
    page: int | None


@dataclass(frozen=True)
class Document:
    id: str
    filename: str
    pages: int | None
    chunks: int
    uploaded_at: str


def collection_name(embedding_model: str) -> str:
    """Vectors of different models can't be compared, so each model has its own collection."""
    return "documents-" + re.sub(r"[^a-zA-Z0-9]+", "-", embedding_model).strip("-")[:200]


class DocumentStore:
    def __init__(self, path: Path, embedding_model: str) -> None:
        path.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(path), settings=ChromaSettings(anonymized_telemetry=False)
        )
        self._collection = self._client.get_or_create_collection(
            collection_name(embedding_model),
            embedding_function=None,  # we bring our own vectors
            configuration={"hnsw": {"space": "cosine"}},
        )

    async def check(self) -> None:
        """Raises when the database can't be read."""
        await _run(self._collection.count)

    async def add(
        self, document: Document, chunks: list[Chunk], vectors: list[list[float]]
    ) -> None:
        await _run(lambda: self._add(document, chunks, vectors))

    def _add(self, document: Document, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        ids = [f"{document.id}-{chunk.index}" for chunk in chunks]
        metadatas = [_metadata(document, chunk) for chunk in chunks]
        texts = [chunk.text for chunk in chunks]
        size = self._client.get_max_batch_size()
        # Back to front: the first chunk is what makes a document count as stored (see
        # documents()), so a write that is cut off is not listed and can be repeated.
        for start in reversed(range(0, len(chunks), size)):
            batch = slice(start, start + size)
            self._collection.upsert(
                ids=ids[batch],
                embeddings=vectors[batch],  # type: ignore[arg-type]
                metadatas=metadatas[batch],  # type: ignore[arg-type]
                documents=texts[batch],
            )

    async def documents(self) -> list[Document]:
        """All documents, the newest first."""
        found = await self._first_chunks({"chunk_index": 0})
        return sorted(found, key=lambda document: document.uploaded_at, reverse=True)

    async def get(self, document_id: str) -> Document | None:
        found = await self._first_chunks(
            {"$and": [{"document_id": document_id}, {"chunk_index": 0}]}
        )
        return found[0] if found else None

    async def _first_chunks(self, where: dict[str, Any]) -> list[Document]:
        result = await _run(lambda: self._collection.get(where=where, include=["metadatas"]))
        return [_document(metadata) for metadata in result["metadatas"] or []]


async def _run(call: Callable[[], T]) -> T:
    """Runs a ChromaDB call in a thread. A failure is logged and becomes an AppError."""
    try:
        return await asyncio.to_thread(call)
    except Exception as error:
        logger.exception("ChromaDB failed")
        raise AppError(
            503, "storage_error", "The document store isn't working. Try again shortly."
        ) from error


def _metadata(document: Document, chunk: Chunk) -> dict[str, str | int]:
    values = {
        "document_id": document.id,
        "filename": document.filename,
        "pages": document.pages,
        "chunks": document.chunks,
        "uploaded_at": document.uploaded_at,
        "chunk_index": chunk.index,
        "page_number": chunk.page,
    }
    return {key: value for key, value in values.items() if value is not None}


def _document(metadata: Mapping[str, Any]) -> Document:
    return Document(
        id=metadata["document_id"],
        filename=metadata["filename"],
        pages=metadata.get("pages"),
        chunks=metadata["chunks"],
        uploaded_at=metadata["uploaded_at"],
    )
