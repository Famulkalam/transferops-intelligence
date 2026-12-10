"""Run the maintained loopback operations workbench without historical reports."""

import argparse
import runpy
import tempfile
from decimal import Decimal
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient

from transferops.api.service import Operations, load_scopes
from transferops.database.settings import make_engine
from transferops.release.history import ARCHIVE, materialize

ROOT = Path(__file__).resolve().parents[1]


def smoke(app: FastAPI, port: int) -> None:
    """Check the new page and authenticated live reads, without writing reviews."""
    headers = {"X-TransferOps-Console": "1"}
    with TestClient(app, base_url=f"http://127.0.0.1:{port}") as client:
        assert client.get("/v1/validation/overview", headers=headers).status_code == 401
        assert client.get("/", headers={"host": "invalid.example"}).status_code == 403
        response = client.get("/")
        assert response.status_code == 200 and "Operations workbench" in response.text
        assert client.get("/v1/validation/overview").status_code == 401
        assert client.get("/v1/locked/overview", headers=headers).status_code == 404
        for split, count in (("development", 6016), ("validation", 2009)):
            prefix = f"/v1/{split}"
            overview = client.get(prefix + "/overview", headers=headers)
            assert overview.status_code == 200
            assert overview.json()["investigation_items"] == count
            queue = client.get(prefix + "/investigations?limit=1", headers=headers).json()
            assert queue["total"] == count
            item = queue["items"][0]
            detail = client.get(prefix + "/transfers/" + item["transfer_id"], headers=headers)
            assert detail.status_code == 200
            assert detail.json()["transfer"]["closure_authorised"] is False
        case = client.get("/v1/validation/transfers/V-TR-001358", headers=headers).json()
        leg = next(r for r in case["instructions"] if r["instruction_id"] == "V-I-0004596")
        assert tuple(Decimal(leg[k]) for k in ("expected", "external", "internal")) == (
            Decimal(298),
            Decimal(298),
            Decimal(0),
        )
        assert case["transfer"]["closure_authorised"] is False
    print("[PASS] Workbench session, live queue, selected financial case and reserved scope")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--allow-reviews", action="store_true")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        raise ValueError("Invalid local port")
    with tempfile.TemporaryDirectory(prefix="transferops-boundary-") as directory:
        scripts = Path(directory)
        materialize(ROOT / ARCHIVE, scripts)
        boundary = runpy.run_path(str(scripts / "transferops-stage12b-live.py"))
        boundary["self_test"]()
        engine = make_engine(ROOT)
        try:
            service = Operations(engine, load_scopes(ROOT, engine), ROOT)
            page = (ROOT / "demo/local.html").read_text(encoding="utf-8")
            page = page.replace("__WRITE_ENABLED__", "true" if args.allow_reviews else "false")
            app: FastAPI = boundary["console"](service, page, args.port, args.allow_reviews)
            smoke(app, args.port)
            if not args.smoke:
                print(f"Open http://127.0.0.1:{args.port}/ (synthetic local console only)")
                uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False)
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
