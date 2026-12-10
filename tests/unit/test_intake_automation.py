"""HTTP intake and retry contracts, with independent fixture expectations."""

import json
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from transferops.automation.intake import CASE, ROUTE, Delivery, add_intake, command
from transferops.operations.journal import project

ROOT = Path(__file__).resolve().parents[2]
TOKEN = "synthetic-test-" + "x" * 32
BODY = {
    "command_id": "external-1",
    "stream": "settlement_events",
    "source_event_id": "external-event-1",
    "quantity": "100",
}
INTERNAL = {
    **BODY,
    "command_id": "internal-1",
    "stream": "custody_movements",
    "source_event_id": "internal-event-1",
}


class Fake:
    def __init__(self) -> None:
        self.data: dict[str, Delivery] = {}
        self.results: dict[str, dict[str, object]] = {}

    def deliver(self, body: Delivery) -> tuple[bool, dict[str, object]]:
        if body.command_id in self.data:
            if self.data[body.command_id] != body:
                raise ValueError("Conflict")
            return False, self.results[body.command_id]
        self.data[body.command_id] = body
        result: dict[str, object] = {
            "state": "RECONCILED" if len(self.data) == 2 else "IN_SETTLEMENT"
        }
        self.results[body.command_id] = result
        return True, result

    def status(self) -> dict[str, object]:
        return {"commands": len(self.data), "state": "IN_SETTLEMENT"}


def test_post_commit_failure_and_retry() -> None:
    app = FastAPI()
    store = Fake()
    add_intake(app, store, TOKEN, inject_failure=True)
    with TestClient(app, headers={"X-TransferOps-Token": TOKEN}) as client:
        assert client.post(ROUTE, json=BODY).status_code == 503
        assert len(store.data) == 1
        retry = client.post(ROUTE, json=BODY)
        assert retry.status_code == 200 and retry.json()["inserted"] is False
        assert client.post(ROUTE, json=INTERNAL).json()["state"] == "RECONCILED"
        assert client.post(ROUTE, json={**BODY, "quantity": "99"}).status_code == 409
        assert len(store.data) == 2
        summary = client.get(ROUTE + "/status").json()
        assert summary["attempts"] == {"external-1": 2, "internal-1": 1}
        assert summary["injected_failures"] == 1


def test_authentication_and_scope() -> None:
    app = FastAPI()
    store = Fake()
    add_intake(app, store, TOKEN)
    with TestClient(app) as client:
        assert client.post(ROUTE, json=BODY).status_code == 401
        assert client.get(ROUTE + "/status").status_code == 401
        assert client.post("/v1/locked/settlement", json=BODY).status_code == 404
        assert not store.data


@pytest.mark.parametrize(
    "change",
    [
        {"quantity": "0"},
        {"quantity": "1.5"},
        {"quantity": 100},
        {"quantity": "NaN"},
        {"stream": "cash_movements"},
        {"command_id": ""},
        {"account_id": "external-account"},
    ],
)
def test_invalid_delivery(change: dict[str, object]) -> None:
    app = FastAPI()
    store = Fake()
    add_intake(app, store, TOKEN)
    with TestClient(app, headers={"X-TransferOps-Token": TOKEN}) as client:
        assert client.post(ROUTE, json={**BODY, **change}).status_code == 422
        assert not store.data


def test_financial_projection() -> None:
    external = command(CASE, Delivery.model_validate(BODY))
    internal = command(CASE, Delivery.model_validate(INTERNAL))
    result = project(CASE, "SECURITY", [external, internal], ROOT)
    assert result["state"] == "RECONCILED"
    assert result["document_recorded"] is False
    rows = result["assessments"]
    assert isinstance(rows, list) and len(rows) == 1
    assert rows[0]["expected"] == rows[0]["external"] == rows[0]["internal"] == Decimal(100)
    assert rows[0]["residual_cross"] == Decimal(0)


def test_workflow_contract() -> None:
    path = ROOT / "automation/workflows/WF02Pilot.json"
    workflow = json.loads(path.read_text())
    assert workflow["active"] is False and workflow["id"] == "TransferOpsWF02Pilot"
    trigger, external, internal = workflow["nodes"]
    assert trigger["type"] == "n8n-nodes-base.manualTrigger"
    assert external["retryOnFail"] is True and external["maxTries"] == 2
    assert "retryOnFail" not in internal
    for node, expected in ((external, BODY), (internal, INTERNAL)):
        params = node["parameters"]
        assert params["method"] == "POST"
        assert params["url"] == '={{ $env.TRANSFEROPS_API_BASE + "/pilot/settlement" }}'
        assert json.loads(params["jsonBody"]) == expected
        assert params["headerParameters"]["parameters"] == [
            {"name": "X-TransferOps-Token", "value": "={{ $env.TRANSFEROPS_API_TOKEN }}"},
        ]
    assert workflow["connections"] == {
        "Manual Trigger": {"main": [[{"node": "External delivery", "type": "main", "index": 0}]]},
        "External delivery": {
            "main": [[{"node": "Internal delivery", "type": "main", "index": 0}]],
        },
    }
