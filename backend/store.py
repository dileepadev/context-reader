"""The vector store: everything that touches ChromaDB.

ChromaDB's client is synchronous, so calls run in a thread to keep the server responsive.
"""

import asyncio
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings


class DocumentStore:
    def __init__(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(path), settings=ChromaSettings(anonymized_telemetry=False)
        )

    async def check(self) -> None:
        """Raises when the database can't be read."""
        await asyncio.to_thread(self._client.list_collections)
