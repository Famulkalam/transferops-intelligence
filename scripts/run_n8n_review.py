"""Run WF06 twice through n8n and independently verify committed review history."""

import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from run_n8n_pilot import IMAGE, docker, require
from sqlalchemy import Engine, text

from transferops.automation.review_workflow import (
    WORKFLOW_ID,
    ReviewPlan,
    archive_bytes,
    expected_responses,
    history_count,
    review_receipt,
    select_plan,
    workflow,
)
from transferops.automation.verification import verify_execution
from transferops.database.settings import make_engine

ROOT = Path(__file__).resolve().parents[1]


def read_history(engine: Engine, plan: ReviewPlan) -> int:
    params = {"run": plan.run_id, "item": plan.item_id}
    with engine.connect() as conn, conn.begin():
        conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        item = conn.execute(
            text(
                "SELECT transfer_id,severity "
                "FROM ops_validation.investigation_items "
                "WHERE run_id=:run AND item_id=:item"
            ),
            params,
        ).one()
        require(tuple(item) == (plan.transfer_id, "CRITICAL"), "Review identity mismatch")
        rows = conn.execute(
            text(
                "SELECT sequence,command_id,actor,action,note "
                "FROM ops_validation.investigation_reviews "
                "WHERE run_id=:run AND item_id=:item ORDER BY sequence"
            ),
            params,
        )
        return history_count([tuple(row) for row in rows])


def get_json(client: httpx.Client, route: str) -> dict[str, object]:
    response = client.get(route)
    response.raise_for_status()
    result = response.json()
    if not isinstance(result, dict):
        raise ValueError("Unexpected API response")
    return result


def run_review(root: Path, engine: Engine) -> None:
    output = root / "data/generated/stage8b2"
    output.mkdir(parents=True, exist_ok=True)
    archive = output / "evidence"
    receipt = output / "runtime_receipt.json"
    receipt.unlink(missing_ok=True)
    prior = {
        stage: archive_bytes(
            archive, (root / "data/generated" / stage / "runtime_receipt.json").read_bytes()
        )
        for stage in ("stage8a", "stage8b1")
    }
    image_id = docker("image", "inspect", "--format", "{{.Id}}", IMAGE)
    require(image_id.startswith("sha256:"), "Missing n8n image identity")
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
            str(root / "scripts/run_operations_api.py"),
            "--serve",
            "--port",
            str(port),
        ],
        cwd=root,
        env=env,
    )
    container = "transferops-review-" + secrets.token_hex(6)
    created = False
    try:
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}", timeout=30, headers={"X-TransferOps-Token": token}
        ) as client:
            for _ in range(120):
                if server.poll() is not None:
                    raise RuntimeError("Review API stopped during startup")
                try:
                    if client.get("/health", timeout=1).status_code == 200:
                        break
                except httpx.RequestError:
                    pass
                time.sleep(1)
            else:
                raise RuntimeError("Review API did not become ready")
            queue = get_json(client, "/v1/validation/investigations?limit=1&severity=CRITICAL")
            plan = select_plan(queue)
            initial = read_history(engine, plan)
            before = get_json(client, f"/v1/validation/transfers/{plan.transfer_id}")
            require(
                client.post(
                    plan.route, json=plan.body(0), headers={"X-TransferOps-Token": "invalid"}
                ).status_code
                == 401,
                "Unauthenticated review not blocked",
            )
            require(
                client.post(plan.route, json={**plan.body(0), "action": "RESOLVE"}).status_code
                == 422,
                "Financial resolution not blocked",
            )
            require(
                client.post(plan.route, json={**plan.body(0), "run_id": "0" * 64}).status_code
                == 409,
                "Stale run not blocked",
            )
            require(read_history(engine, plan) == initial, "Invalid action mutated history")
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
            with tempfile.TemporaryDirectory(prefix="transferops-review-") as tmp:
                definition = Path(tmp) / "WF06Pilot.json"
                definition.write_text(json.dumps(workflow(plan), indent=2) + "\n")
                definition_hash = archive_bytes(archive, definition.read_bytes())
                docker("cp", str(definition), f"{container}:/home/node/WF06Pilot.json")
                docker(
                    "exec", container, "n8n", "import:workflow", "--input=/home/node/WF06Pilot.json"
                )
            invocation = ("exec", container, "n8n", "execute", f"--id={WORKFLOW_ID}", "--rawOutput")
            first = verify_execution(docker(*invocation), expected_responses(plan, initial))
            require(read_history(engine, plan) == 2, "First review history mismatch")
            replay = verify_execution(docker(*invocation), expected_responses(plan, 2))
            require(read_history(engine, plan) == 2, "Replay changed review history")
            require(
                client.post(
                    plan.route, json={**plan.body(0), "note": "Conflicting demo note"}
                ).status_code
                == 409,
                "Conflicting review not blocked",
            )
            after = get_json(client, f"/v1/validation/transfers/{plan.transfer_id}")
            require(
                {k: v for k, v in before.items() if k != "reviews"}
                == {k: v for k, v in after.items() if k != "reviews"},
                "Financial evidence changed",
            )
            require(read_history(engine, plan) == 2, "Unexpected final review history")
            report = review_receipt(plan, initial, first, replay, prior)
            report.update(
                {
                    "image_id": image_id,
                    "workflow_hash": definition_hash,
                    "unauthorised_rejected": True,
                    "financial_resolution_rejected": True,
                    "conflicting_replay_rejected": True,
                    "financial_evidence_unchanged": True,
                    "stale_run_rejected": True,
                }
            )
            content = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
            archive_bytes(archive, content)
            temporary = receipt.with_suffix(".tmp")
            temporary.write_bytes(content)
            temporary.replace(receipt)
            print(json.dumps(report, indent=2, sort_keys=True), flush=True)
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
    print("ALL STAGE 8B.2 REAL REVIEW AND REPLAY CONTROLS PASSED", flush=True)


def main() -> None:
    engine = make_engine(ROOT)
    try:
        run_review(ROOT, engine)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
