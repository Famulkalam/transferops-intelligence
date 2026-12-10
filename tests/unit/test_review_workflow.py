"""Review workflow contract, fail-closed history and evidence tests."""

import json
from pathlib import Path

import pytest

from transferops.automation.review_workflow import (
    ACTIONS,
    ACTOR,
    COMMANDS,
    NAMES,
    NOTES,
    ReviewPlan,
    archive_bytes,
    expected_responses,
    history_count,
    review_receipt,
    select_plan,
    workflow,
)
from transferops.automation.verification import fingerprint

PLAN = ReviewPlan("a" * 64, "b" * 64, "VAL-TEST-1")
ROWS: list[tuple[object, ...]] = [
    (1, COMMANDS[0], ACTOR, ACTIONS[0], NOTES[0]),
    (2, COMMANDS[1], ACTOR, ACTIONS[1], NOTES[1]),
]


def queue() -> dict[str, object]:
    return {
        "run_id": PLAN.run_id,
        "total": 771,
        "items": [
            {
                "item_id": PLAN.item_id,
                "transfer_id": PLAN.transfer_id,
                "severity": "CRITICAL",
            }
        ],
    }


def test_plan_and_workflow() -> None:
    assert select_plan(queue()) == PLAN
    definition = workflow(PLAN)
    assert definition["active"] is False
    nodes = definition["nodes"]
    assert isinstance(nodes, list)
    assert len(nodes) == 3
    assert nodes[0]["type"] == "n8n-nodes-base.manualTrigger"
    for i, name in enumerate(NAMES):
        node = nodes[i + 1]
        assert node["name"] == name
        params = node["parameters"]
        assert params["method"] == "POST"
        assert PLAN.route in params["url"]
        assert json.loads(params["jsonBody"]) == PLAN.body(i)
        assert params["headerParameters"]["parameters"][0]["value"].startswith("={{ $env.")
    assert workflow(PLAN) == definition


@pytest.mark.parametrize(
    "change",
    [
        {"total": 770},
        {"items": []},
        {"items": [None]},
        {"run_id": None},
        {"items": [{"severity": "MONITOR"}]},
        {"items": [{"severity": "CRITICAL"}]},
    ],
)
def test_invalid_queue(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        select_plan({**queue(), **change})


@pytest.mark.parametrize(
    "run_id,item_id,tid",
    [
        ("bad", "b" * 64, "T"),
        ("a" * 64, "bad", "T"),
        ("a" * 64, "b" * 64, "../T"),
    ],
)
def test_invalid_identity(run_id: str, item_id: str, tid: str) -> None:
    with pytest.raises(ValueError):
        ReviewPlan(run_id, item_id, tid)


@pytest.mark.parametrize("count", [0, 1, 2])
def test_resume_and_receipt(count: int) -> None:
    assert history_count(ROWS[:count]) == count
    first = expected_responses(PLAN, count)
    replay = expected_responses(PLAN, 2)
    assert list(first.values()) == [PLAN.response(0, count == 0), PLAN.response(1, count < 2)]
    assert list(replay.values()) == [PLAN.response(0, False), PLAN.response(1, False)]
    hashes = {key: fingerprint(value) for key, value in first.items()}
    replay_hashes = {key: fingerprint(value) for key, value in replay.items()}
    receipt = review_receipt(PLAN, count, hashes, replay_hashes, {})
    assert receipt["new_reviews"] == 2 - count
    assert receipt["financial_closure_authorised"] is False
    with pytest.raises(ValueError, match="fingerprints"):
        review_receipt(PLAN, count, {}, replay_hashes, {})


@pytest.mark.parametrize("rows", [ROWS[::-1], [ROWS[1]], [*ROWS, ROWS[1]]])
def test_invalid_history(rows: list[tuple[object, ...]]) -> None:
    with pytest.raises(ValueError, match="history"):
        history_count(rows)


def test_archive_replay_and_corruption(tmp_path: Path) -> None:
    original = b'{"status":"verified"}'
    first = archive_bytes(tmp_path, original)
    assert archive_bytes(tmp_path, original) == first
    assert len(list(tmp_path.iterdir())) == 1
    path = tmp_path / (first + ".json")
    assert path.read_bytes() == original
    path.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="fingerprint"):
        archive_bytes(tmp_path, original)


def test_invalid_initial_count() -> None:
    with pytest.raises(ValueError, match="count"):
        expected_responses(PLAN, 3)
