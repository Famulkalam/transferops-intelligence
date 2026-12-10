"""Local tests for workflow definition and actual-execution receipt validation."""

import json
from pathlib import Path

import pytest

from transferops.automation.verification import WORKFLOWS, fingerprint, plan, verify_execution

ROOT = Path(__file__).resolve().parents[2]


def sample() -> dict[str, object]:
    return {
        "finished": True,
        "status": "success",
        "data": {
            "resultData": {
                "runData": {
                    "Manual Trigger": [{}],
                    "Overview": [{"data": {"main": [[{"json": {"count": 2}}]]}}],
                }
            }
        },
    }


@pytest.mark.parametrize("wf", WORKFLOWS)
def test_definitions(wf: str) -> None:
    routes = plan(ROOT / "automation/workflows" / f"{wf}.json")
    assert len(routes) == {"WF03": 2, "WF04": 3, "WF07": 4}[wf]


def test_real_result_shape() -> None:
    stdout = "n8n initialisation\n" + json.dumps(sample(), indent=2)
    assert verify_execution(stdout, {"Overview": {"count": 2}}) == {
        "Overview": fingerprint({"count": 2})
    }


def test_mismatch() -> None:
    with pytest.raises(ValueError, match="response mismatch"):
        verify_execution(json.dumps(sample()), {"Overview": {"count": 3}})


def test_unfinished() -> None:
    payload = sample()
    payload["finished"] = False
    with pytest.raises(ValueError, match="did not finish"):
        verify_execution(json.dumps(payload), {"Overview": {"count": 2}})


def test_missing_result() -> None:
    with pytest.raises(ValueError, match="No unique"):
        verify_execution("CLI said success", {})


def test_duplicate_result() -> None:
    text = json.dumps(sample())
    with pytest.raises(ValueError, match="No unique"):
        verify_execution(text + "\n" + text, {})


def test_unsafe_definition(tmp_path: Path) -> None:
    path = ROOT / "automation/workflows/WF03.json"
    payload = json.loads(path.read_text())
    payload["nodes"][1]["parameters"]["method"] = "POST"
    changed = tmp_path / path.name
    changed.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="Unexpected HTTP node"):
        plan(changed)
