import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from config import Settings
from evaluation import log_retrieval
from logging_config import configure_logging
from main import create_app
from retrieval import apply_guardrail
from store import Match


def entries(settings: Settings) -> list[dict[str, Any]]:
    lines = (settings.log_dir / "retrieval.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines]


def test_signals(settings: Settings) -> None:
    configure_logging(settings.model_copy(update={"log_level": "ERROR"}))
    matches = [Match("d", "a.pdf", 1, i, "text", 0.1 * (i + 1)) for i in range(5)]
    retrieval = apply_guardrail(matches, 0.45)
    log_retrieval("Why?", retrieval, cited={3, 1})
    log_retrieval("Why?", retrieval)
    log_retrieval("Why?", apply_guardrail(matches, 0.05), cited=set())
    answered, searched, filtered = entries(settings)
    assert (answered["found"], answered["kept"], answered["best_distance"]) == (5, 4, 0.1)
    assert (answered["cited"], answered["cited_share"]) == ([1, 3], 0.5)
    assert (searched["cited"], searched["cited_share"]) == (None, None)
    assert (filtered["guardrail_triggered"], filtered["cited_share"]) == (True, None)


@pytest.mark.parametrize("include", [False, True])
def test_the_question_is_only_logged_when_asked(
    settings: Settings, tmp_path: Path, include: bool
) -> None:
    app = create_app(settings.model_copy(update={"log_query_text": include}))
    with TestClient(app) as client:
        client.get("/retrieve", params={"query": "Where is Zanzibar?"})
    (entry,) = entries(settings)
    assert entry.get("question") == ("Where is Zanzibar?" if include else None)
    assert entry["question_length"] == 18
    text = "".join(path.read_text() for path in (tmp_path / "logs").iterdir())
    assert ("Zanzibar" in text) is include
