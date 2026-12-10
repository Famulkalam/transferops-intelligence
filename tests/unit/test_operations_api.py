"""HTTP contract tests with an isolated service; no financial writes."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from transferops.api.app import create_app
from transferops.api.service import Scope

TOKEN = "test-only-" + "x" * 32
RUN = "a" * 64
HEADERS = {"X-TransferOps-Token": TOKEN}


class FakeOperations:
    def __init__(self) -> None:
        self.commands: dict[str, tuple[str, str]] = {}

    def scope(self, split: str) -> Scope:
        if split != "development":
            raise KeyError(split)
        rows: list[dict[str, object]] = [
            {"item_id": "one", "severity": "CRITICAL", "rank": 1},
            {"item_id": "two", "severity": "MONITOR", "rank": 2},
        ]
        return Scope(
            RUN,
            "b" * 64,
            {"ranked_investigations": rows, "corporate_action_alerts": [rows[0]]},
            {"investigation_items": 2},
        )

    def detail(self, split: str, transfer_id: str) -> dict[str, object]:
        if transfer_id != "T1":
            raise KeyError(transfer_id)
        return {"run_id": RUN, "expected": Decimal("100.25"), "closure_authorised": False}

    def review(
        self, split: str, run_id: str, item_id: str, command_id: str, action: str, note: str
    ) -> bool:
        if run_id != RUN:
            raise ValueError("Stale")
        if item_id != "one":
            raise KeyError(item_id)
        previous = self.commands.get(command_id)
        if previous is not None:
            if previous != (action, note):
                raise ValueError("Conflict")
            return False
        self.commands[command_id] = (action, note)
        return True


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(FakeOperations(), TOKEN), headers=HEADERS)


def test_health_and_authentication() -> None:
    with TestClient(create_app(FakeOperations(), TOKEN)) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/v1/development/overview").status_code == 401
        assert client.get("/v1/development/overview", headers=HEADERS).status_code == 200
    with pytest.raises(ValueError, match="token"):
        create_app(FakeOperations(), "short")


@pytest.mark.parametrize("split", ["locked", "unknown", "ops_development"])
def test_split_rejection(client: TestClient, split: str) -> None:
    assert client.get(f"/v1/{split}/overview").status_code == 404


def test_queue_pagination(client: TestClient) -> None:
    url = "/v1/development/investigations"
    assert client.get(url + "?limit=1").json()["items"][0]["rank"] == 1
    assert client.get(url + "?offset=1&limit=1").json()["items"][0]["rank"] == 2
    assert client.get(url + "?severity=MONITOR").json()["total"] == 1
    assert client.get(url + "?offset=2").json()["items"] == []
    assert client.get("/v1/development/alerts").json()["total"] == 1


@pytest.mark.parametrize("query", ["limit=0", "limit=201", "offset=-1", "severity=OTHER"])
def test_invalid_queue_query(client: TestClient, query: str) -> None:
    assert client.get("/v1/development/investigations?" + query).status_code == 422


def test_exact_financial_serialisation(client: TestClient) -> None:
    detail = client.get("/v1/development/transfers/T1").json()
    assert detail["expected"] == "100.25"
    assert detail["closure_authorised"] is False
    assert client.get("/v1/development/transfers/missing").status_code == 404


def test_review_replay(client: TestClient) -> None:
    url = "/v1/development/investigations/one/reviews"
    payload = {"run_id": RUN, "command_id": "C1", "action": "ACKNOWLEDGE", "note": "Review"}
    first = client.post(url, json=payload)
    assert first.status_code == 200 and first.json()["inserted"] is True
    assert first.json()["financial_closure_authorised"] is False
    assert client.post(url, json=payload).json()["inserted"] is False
    assert client.post(url, json={**payload, "note": "Changed"}).status_code == 409
    assert client.post(url, json={**payload, "run_id": "c" * 64}).status_code == 409
    assert client.post(url.replace("/one/", "/none/"), json=payload).status_code == 404


@pytest.mark.parametrize("change", [{"action": "RESOLVE"}, {"actor": "other"}, {"note": " "}])
def test_review_guard(client: TestClient, change: dict[str, str]) -> None:
    payload = {"run_id": RUN, "command_id": "C2", "action": "ACKNOWLEDGE", "note": "Review"}
    result = client.post("/v1/development/investigations/one/reviews", json={**payload, **change})
    assert result.status_code == 422
