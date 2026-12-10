"""Run the local API, or execute an authenticated read-only HTTP smoke test."""

import argparse
import os
import secrets
from pathlib import Path

import uvicorn
from fastapi.testclient import TestClient

from transferops.api.app import create_app
from transferops.api.service import Operations, load_scopes
from transferops.database.settings import make_engine

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    token = os.environ.get("TRANSFEROPS_API_TOKEN", "") if args.serve else secrets.token_hex(32)
    engine = make_engine(ROOT)
    try:
        app = create_app(Operations(engine, load_scopes(ROOT, engine), ROOT), token)
        if args.serve:
            uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False)
            return
        with TestClient(app) as client:
            headers = {"X-TransferOps-Token": token}
            assert client.get("/health").status_code == 200
            assert client.get("/v1/development/overview").status_code == 401
            for split, total, alerts in (("development", 6016, 330), ("validation", 2009, 101)):
                prefix = f"/v1/{split}"
                overview = client.get(prefix + "/overview", headers=headers)
                assert overview.status_code == 200
                assert overview.json()["investigation_items"] == total
                queue = client.get(prefix + "/investigations?limit=1", headers=headers).json()
                assert queue["total"] == total
                item = queue["items"][0]
                detail = client.get(prefix + "/transfers/" + item["transfer_id"], headers=headers)
                assert detail.status_code == 200 and detail.json()["instructions"]
                assert detail.json()["run_id"] == queue["run_id"]
                assert client.get(prefix + "/alerts", headers=headers).json()["total"] == alerts
                print(f"[PASS] {split}: {total} queue items, {alerts} alert candidates")
            assert client.get("/v1/locked/overview", headers=headers).status_code == 404
        print("ALL STAGE 7 AUTHENTICATED API SMOKE CONTROLS PASSED")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
