import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from samples import make_pdf

from config import Settings
from main import create_app
from retrieval import apply_guardrail
from store import Chunk, Document, DocumentStore, Match


def match(distance: float, index: int = 0) -> Match:
    return Match("d", "a.pdf", 1, index, f"text {index}", distance)


def test_the_threshold_itself_still_passes() -> None:
    result = apply_guardrail([match(0.7501, 1), match(0.75, 2), match(0.2, 3)], 0.75)
    assert [(source.number, source.distance) for source in result.sources] == [(1, 0.2), (2, 0.75)]
    assert (result.found, result.best_distance) == (3, 0.2)
    assert not result.guardrail_triggered


def test_everything_too_far_away_triggers_the_guardrail() -> None:
    result = apply_guardrail([match(0.9), match(0.8)], 0.75)
    assert result.sources == []
    assert result.best_distance == 0.8
    assert result.guardrail_triggered


def test_nothing_to_search_is_not_the_guardrail() -> None:
    result = apply_guardrail([], 0.75)
    assert (result.sources, result.best_distance) == ([], None)
    assert not result.guardrail_triggered


async def test_search_returns_the_closest_chunks_first(tmp_path: Path) -> None:
    store = DocumentStore(tmp_path, "m")
    chunks = [Chunk(f"text {i}", i, i + 1) for i in range(4)]
    vectors = [[0.0, 1.0], [1.0, 1.0], [1.0, 0.0], [-1.0, 0.0]]
    await store.add(Document("d", "a.pdf", 4, 4, "now"), chunks, vectors)
    matches = await store.search([1.0, 0.0], 3)
    assert [found.chunk_index for found in matches] == [2, 1, 0]
    assert [found.distance for found in matches] == pytest.approx([0, 0.2929, 1], abs=1e-4)
    assert (matches[0].text, matches[0].page, matches[0].filename) == ("text 2", 3, "a.pdf")
    # Asking for more than there is returns what there is.
    assert len(await store.search([1.0, 0.0], 20)) == 4


def test_retrieve_finds_the_page_with_the_answer(client: TestClient, tmp_path: Path) -> None:
    pdf = make_pdf("Staff get 25 days of holiday a year.", "Lunch is served at noon.")
    assert client.post("/upload", files={"file": ("handbook.pdf", pdf)}).status_code == 201

    body = client.get("/retrieve", params={"query": "How many holidays do staff get?"}).json()
    assert body["sources"][0]["page"] == 1
    assert body["sources"][0]["filename"] == "handbook.pdf"
    assert body["sources"][0]["number"] == 1
    assert body["guardrail_triggered"] is False

    body = client.get("/retrieve", params={"query": "quantum chromodynamics"}).json()
    assert body["sources"] == []
    assert body["guardrail_triggered"] is True

    lines = (tmp_path / "logs" / "app.jsonl").read_text().splitlines()
    logged = [json.loads(line) for line in lines if '"/retrieve"' in line]
    assert [line["guardrail_triggered"] for line in logged] == [False, True]


def test_retrieve_without_documents(client: TestClient) -> None:
    body = client.get("/retrieve", params={"query": "Anything?"}).json()
    assert (body["sources"], body["found"], body["guardrail_triggered"]) == ([], 0, False)
    assert client.get("/retrieve").status_code == 422


def test_the_settings_control_the_search(settings: Settings) -> None:
    strict = settings.model_copy(update={"top_k": 2, "similarity_threshold": 0.0})
    with TestClient(create_app(strict)) as client:
        pdf = make_pdf("Lunch at noon", "Lunch at one", "Lunch at two")
        client.post("/upload", files={"file": ("menu.pdf", pdf)})
        body = client.get("/retrieve", params={"query": "When is lunch?"}).json()
    assert (body["found"], body["threshold"], body["sources"]) == (2, 0.0, [])


def test_the_threshold_depends_on_the_provider() -> None:
    def threshold(**values: object) -> float:
        return Settings(_env_file=None, **values).distance_threshold  # type: ignore[arg-type]

    assert threshold() == 0.75
    assert threshold(ai_provider="demo") == 0.9
    assert threshold(ai_provider="demo", similarity_threshold=0.5) == 0.5
