"""Execute the actual n8n settlement pilot and independently verify committed journal rows."""

import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from decimal import Decimal
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI
from run_n8n_pilot import IMAGE, docker, require
from sqlalchemy import text

from transferops.automation.intake import CASE, ROUTE, Delivery, JournalIntake, add_intake, command
from transferops.automation.verification import verify_execution
from transferops.database.settings import make_engine
from transferops.operations.journal import read_history
from transferops.operations.persistence import encode

ROOT = Path(__file__).resolve().parents[1]
EXTERNAL = Delivery(
    command_id="external-1",
    stream="settlement_events",
    source_event_id="external-event-1",
    quantity="100",
)
INTERNAL = Delivery(
    command_id="internal-1",
    stream="custody_movements",
    source_event_id="internal-event-1",
    quantity="100",
)


def verify_journal(root: Path) -> int:
    engine = make_engine(root)
    try:
        with engine.begin() as conn:
            exists = conn.execute(
                text("SELECT case_id FROM ops_pilot.cases WHERE case_id=:id"), {"id": CASE}
            ).one_or_none()
            if exists is None:
                return 0
            fixture, commands, result = read_history(conn, CASE, root)
            expected = [command(CASE, EXTERNAL), command(CASE, INTERNAL)]
            require(
                fixture == "SECURITY"
                and commands == expected[: len(commands)]
                and len(commands) <= 2,
                "Unexpected pilot journal history",
            )
            ids = list(
                conn.execute(
                    text(
                        "SELECT command_id FROM ops_pilot.journal "
                        "WHERE case_id=:id ORDER BY sequence"
                    ),
                    {"id": CASE},
                ).scalars()
            )
            require(
                ids == ["external-1", "internal-1"][: len(commands)], "Command identity mismatch"
            )
            if len(commands) == 2:
                require(
                    result["state"] == "RECONCILED" and result["review_required"] is False,
                    "Unexpected financial state",
                )
                assessments = json.loads(encode(result["assessments"]))
                require(len(assessments) == 1, "Instruction count mismatch")
                row = assessments[0]
                require(
                    all(
                        Decimal(str(row[key])) == Decimal(100)
                        for key in (
                            "expected",
                            "external",
                            "internal",
                        )
                    ),
                    "Unexpected financial amounts",
                )
                require(
                    all(
                        Decimal(str(row[key])) == Decimal(0)
                        for key in (
                            "residual_external",
                            "residual_internal",
                            "residual_cross",
                        )
                    ),
                    "Residual mismatch",
                )
                require(
                    result["document_recorded"] is False, "Unexpected administrative completion"
                )
            return len(commands)
    finally:
        engine.dispose()


def serve(root: Path, port: int) -> None:
    engine = make_engine(root)
    try:
        app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
        add_intake(
            app,
            JournalIntake(engine, root),
            os.environ["TRANSFEROPS_API_TOKEN"],
            inject_failure=True,
        )
        uvicorn.run(app, host="127.0.0.1", port=port, access_log=False)
    finally:
        engine.dispose()


def expected(body: Delivery, inserted: bool, state: str) -> dict[str, object]:
    return {
        "case_id": CASE,
        "command_id": body.command_id,
        "inserted": inserted,
        "state": state,
        "authoritative_ledger_modified": False,
    }


def execute(root: Path) -> None:
    initial = verify_journal(root)
    output = root / "data/generated/stage8b1"
    output.mkdir(parents=True, exist_ok=True)
    receipt = output / "runtime_receipt.json"
    receipt.unlink(missing_ok=True)
    image_id = docker("image", "inspect", "--format", "{{.Id}}", IMAGE)
    require(image_id.startswith("sha256:"), "Pinned Stage 8A image unavailable")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    token = secrets.token_hex(32)
    env = {
        **os.environ,
        "TRANSFEROPS_API_TOKEN": token,
        "TRANSFEROPS_API_BASE": f"http://host.docker.internal:{port}",
    }
    server = subprocess.Popen(
        [
            sys.executable,
            str(Path(__file__).resolve()),
            "--serve",
            "--repo",
            str(root),
            "--port",
            str(port),
        ],
        cwd=root,
        env=env,
    )
    container = "transferops-intake-" + secrets.token_hex(6)
    created = False
    try:
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}", headers={"X-TransferOps-Token": token}, timeout=30
        ) as client:
            for _ in range(120):
                if server.poll() is not None:
                    raise RuntimeError("Pilot server exited")
                try:
                    if client.get(ROUTE + "/status", timeout=1).status_code == 200:
                        break
                except httpx.RequestError:
                    pass
                time.sleep(1)
            else:
                raise RuntimeError("Pilot server did not become ready")
            require(
                client.post(
                    ROUTE, json=EXTERNAL.model_dump(), headers={"X-TransferOps-Token": "invalid"}
                ).status_code
                == 401,
                "Unauthenticated intake was not blocked",
            )
            docker(
                "run",
                "--rm",
                "-d",
                "--name",
                container,
                "--entrypoint",
                "node",
                "-e",
                "TRANSFEROPS_API_TOKEN",
                "-e",
                "TRANSFEROPS_API_BASE",
                "-e",
                "N8N_BLOCK_ENV_ACCESS_IN_NODE=false",
                "-e",
                "N8N_DIAGNOSTICS_ENABLED=false",
                "-e",
                "N8N_VERSION_NOTIFICATIONS_ENABLED=false",
                "-e",
                "N8N_ENFORCE_SETTINGS_FILE_PERMISSIONS=true",
                image_id,
                "-e",
                "setInterval(()=>{}, 3600000)",
                env=env,
            )
            created = True
            require(
                docker("exec", container, "n8n", "--version").splitlines()[-1] == "3.5.6",
                "Unexpected n8n runtime",
            )
            workflow = ROOT / "automation/workflows/WF02Pilot.json"
            docker("cp", str(workflow), f"{container}:/home/node/WF02Pilot.json")
            docker("exec", container, "n8n", "import:workflow", "--input=/home/node/WF02Pilot.json")
            invocation = (
                "exec",
                container,
                "n8n",
                "execute",
                "--id=TransferOpsWF02Pilot",
                "--rawOutput",
            )
            first = verify_execution(
                docker(*invocation),
                {
                    "External delivery": expected(EXTERNAL, False, "IN_SETTLEMENT"),
                    "Internal delivery": expected(INTERNAL, initial < 2, "RECONCILED"),
                },
            )
            replay = verify_execution(
                docker(*invocation),
                {
                    "External delivery": expected(EXTERNAL, False, "IN_SETTLEMENT"),
                    "Internal delivery": expected(INTERNAL, False, "RECONCILED"),
                },
            )
            status = client.get(ROUTE + "/status")
            status.raise_for_status()
            require(
                status.json()
                == {
                    "commands": 2,
                    "state": "RECONCILED",
                    "attempts": {"external-1": 3, "internal-1": 2},
                    "injected_failures": 1,
                },
                "Automatic retry or replay counts differ",
            )
            conflict = EXTERNAL.model_dump()
            conflict["quantity"] = "99"
            require(
                client.post(ROUTE, json=conflict).status_code == 409,
                "Conflicting replay not rejected",
            )
            require(verify_journal(root) == 2, "Persistent journal replay failed")
            report = {
                "scope": "isolated_synthetic_intake",
                "image_id": image_id,
                "initial_commands": initial,
                "final_commands": 2,
                "new_commands": 2 - initial,
                "successful_workflow_executions": 2,
                "successful_http_attempts": 4,
                "post_commit_failures": 1,
                "automatic_retries": 1,
                "replay_new_commands": 0,
                "unauthorised_rejected": True,
                "conflicting_replay_rejected": True,
                "first_node_hashes": first,
                "replay_node_hashes": replay,
                "state": "RECONCILED",
                "administrative_completion": False,
                "authoritative_ledger_modified": False,
            }
            temporary = receipt.with_suffix(".tmp")
            temporary.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
            temporary.replace(receipt)
    finally:
        if created:
            try:
                subprocess.run(
                    ["docker", "stop", container], capture_output=True, check=False, timeout=60
                )
            except (OSError, subprocess.TimeoutExpired):
                print(f"[WARNING] Check pilot container cleanup: {container}", flush=True)
        server.terminate()
        try:
            server.wait(timeout=15)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()
    print("ALL STAGE 8B.1 REAL INTAKE AND AUTOMATIC RETRY CONTROLS PASSED", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--serve", action="store_true")
    args = parser.parse_args()
    if args.serve:
        serve(args.repo.resolve(), args.port)
    else:
        execute(args.repo.resolve())


if __name__ == "__main__":
    main()
