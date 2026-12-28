import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cost_tracker import ModelCall, RequestCost, estimate_cost, price_of, record_cost


@pytest.mark.parametrize(
    ("call", "cost"),
    [
        # 1,200 / 1M x $2.50 = $0.0030 and 300 / 1M x $10 = $0.0030
        (ModelCall("gpt-4o", 1200, 300), 0.0060),
        (ModelCall("gpt-4o-2024-11-20", 1200, 300), 0.0060),
        # This version has its own price: 1,200 x $5 + 300 x $15
        (ModelCall("gpt-4o-2024-05-13", 1200, 300), 0.0105),
        (ModelCall("gpt-4o-mini-2024-07-18", 1_000_000, 1_000_000), 0.75),
        (ModelCall("text-embedding-3-small", 50_000), 0.001),
        (ModelCall("demo", 5000, 5000), 0.0),
        (ModelCall("gpt-4o", 0, 0), 0.0),
        (ModelCall("gpt-4o", None, None), None),
        (ModelCall("qwen3:4b", 1200, 300), None),
    ],
)
def test_costs_match_hand_calculated_values(call: ModelCall, cost: float | None) -> None:
    assert estimate_cost(call) == (None if cost is None else pytest.approx(cost, abs=1e-12))


@pytest.mark.parametrize("model", ["gpt-4o-audio", "gpt-4", "gpt-4o-mini-tts", "", "my-gpt-4o"])
def test_similar_names_do_not_get_a_price(model: str) -> None:
    assert price_of(model) is None


def test_a_request_adds_up_its_calls() -> None:
    embedding = ModelCall("text-embedding-3-small", 10)
    # 10 x $0.02 + 1,200 x $2.50 + 300 x $10, per million
    assert record_cost(embedding, ModelCall("gpt-4o", 1200, 300)) == RequestCost(
        embedding_tokens=10,
        prompt_tokens=1200,
        completion_tokens=300,
        total_tokens=1510,
        cost_usd=0.0060002,
    )
    assert record_cost(embedding).cost_usd == 2e-7


def test_one_unknown_part_makes_the_cost_unknown() -> None:
    known = ModelCall("text-embedding-3-small", 10)
    cost = record_cost(known, ModelCall("other", 1200, 300))
    assert (cost.total_tokens, cost.cost_usd) == (1510, None)
    cost = record_cost(known, ModelCall("gpt-4o", None, None))
    assert (cost.prompt_tokens, cost.total_tokens, cost.cost_usd) == (None, 10, None)


def test_every_paid_request_is_logged_once(client: TestClient, tmp_path: Path) -> None:
    files = {"file": ("a.txt", b"Lunch is served at noon.")}
    uploaded = client.post("/upload", files=files)
    client.post("/upload", files=files)  # known already, so it costs nothing
    client.get("/retrieve", params={"query": "When is lunch?"})
    lines = (tmp_path / "logs" / "cost.jsonl").read_text().splitlines()
    first, second = [json.loads(line) for line in lines]
    assert first["request_id"] == uploaded.headers["x-request-id"]
    assert first["embedding_model"] == "demo"
    assert first["chat_model"] is None
    assert first["embedding_tokens"] == first["total_tokens"] > 0
    assert second["cost_usd"] == 0
