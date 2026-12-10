"""Live database-backed read-only API verification; no review records inserted."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from transferops.api.app import create_app
from transferops.api.service import Operations, load_scopes
from transferops.database.settings import make_engine

ROOT = Path(__file__).resolve().parents[2]
TOKEN = "synthetic-test-" + "x" * 32


@pytest.mark.skipif(os.environ.get("TRANSFEROPS_LIVE_DB") != "1", reason="Live DB opt-in")
@pytest.mark.parametrize(
    "split,total,alerts",
    [("development", 6016, 330), ("validation", 2009, 101)],
)
def test_api_current_run(split: str, total: int, alerts: int) -> None:
    engine = make_engine(ROOT)
    try:
        service = Operations(engine, load_scopes(ROOT, engine), ROOT)
        app = create_app(service, TOKEN)
        with TestClient(app, headers={"X-TransferOps-Token": TOKEN}) as client:
            prefix = f"/v1/{split}"
            overview = client.get(prefix + "/overview").json()
            queue = client.get(prefix + "/investigations?limit=1").json()
            assert overview["investigation_items"] == queue["total"] == total
            assert overview["run_id"] == queue["run_id"]
            row = queue["items"][0]
            detail = client.get(prefix + "/transfers/" + row["transfer_id"]).json()
            assert detail["run_id"] == queue["run_id"]
            assert detail["transfer"]["closure_authorised"] is False
            assert all(isinstance(leg["expected"], str) for leg in detail["instructions"])
            assert client.get(prefix + "/alerts").json()["total"] == alerts
            assert client.get(prefix + "/transfers/NOT-FOUND").status_code == 404
            body = {
                "run_id": "0" * 64,
                "action": "ACKNOWLEDGE",
                "command_id": "TEST",
                "note": "Stale run must be rejected",
            }
            assert (
                client.post(
                    prefix + "/investigations/" + row["item_id"] + "/reviews", json=body
                ).status_code
                == 409
            )
    finally:
        engine.dispose()
