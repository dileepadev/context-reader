from pathlib import Path

import pytest

from errors import AppError
from store import Chunk, Document, DocumentStore, collection_name

DOCUMENT = Document("d1", "a.pdf", pages=2, chunks=3, uploaded_at="2026-01-01T00:00:00+00:00")
CHUNKS = [Chunk("one", 0, 1), Chunk("two", 1, 1), Chunk("three", 2, 2)]
VECTORS = [[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]]


async def test_documents_survive_a_restart(tmp_path: Path) -> None:
    await DocumentStore(tmp_path, "m").add(DOCUMENT, CHUNKS, VECTORS)
    reopened = DocumentStore(tmp_path, "m")
    assert await reopened.documents() == [DOCUMENT]
    assert await reopened.get("d1") == DOCUMENT
    assert await reopened.get("d2") is None


async def test_each_embedding_model_has_its_own_documents(tmp_path: Path) -> None:
    await DocumentStore(tmp_path, "one").add(DOCUMENT, CHUNKS, VECTORS)
    other = DocumentStore(tmp_path, "two")
    assert await other.documents() == []
    await other.add(DOCUMENT, CHUNKS, [[1.0, 0.0, 0.0]] * 3)  # another vector size is fine


async def test_a_write_that_is_cut_off_is_not_listed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = DocumentStore(tmp_path, "m")
    monkeypatch.setattr(store._client, "get_max_batch_size", lambda: 2)
    broken = [[1.0, 0.0, 0.0], *VECTORS[1:]]  # the first batch by position is written last
    with pytest.raises(AppError, match="document store"):
        await store.add(DOCUMENT, CHUNKS, broken)
    assert await store.documents() == []
    await store.add(DOCUMENT, CHUNKS, VECTORS)
    assert await store.documents() == [DOCUMENT]
    assert store._collection.count() == 3


@pytest.mark.parametrize("model", ["text-embedding-3-small", "BAAI/bge-m3", "x" * 600, "nomic:v1."])
def test_collection_names_are_valid(tmp_path: Path, model: str) -> None:
    DocumentStore(tmp_path, model)
    assert collection_name(model).startswith("documents-")
