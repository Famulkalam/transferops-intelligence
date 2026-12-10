"""Execute real read-only n8n workflows against a loopback Uvicorn server."""

import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

from transferops.automation.verification import WORKFLOWS, execution_payload, plan, verify_execution

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "n8nio/n8n:3.5.6"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def docker(*args: str, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(
        ["docker", *args], capture_output=True, text=True, env=env, timeout=600, check=False
    )
    if result.returncode:
        raise RuntimeError(f"Docker command {args[0]} failed; exit {result.returncode}")
    return result.stdout.strip()


def request(client: httpx.Client, route: str) -> object:
    result = client.get(route)
    result.raise_for_status()
    value: object = result.json()
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    args = parser.parse_args()
    root = args.repo.resolve()
    workflows = ROOT / "automation/workflows"
    plans = {wf: plan(workflows / f"{wf}.json") for wf in WORKFLOWS}
    output = root / "data/generated/stage8a"
    output.mkdir(parents=True, exist_ok=True)
    receipt = output / "runtime_receipt.json"
    # Do not leave a previous successful receipt after a failed re-execution.
    receipt.unlink(missing_ok=True)
    print(f"Pulling pinned n8n image {IMAGE}", flush=True)
    docker("pull", IMAGE)
    image_id = docker("image", "inspect", "--format", "{{.Id}}", IMAGE)
    require(image_id.startswith("sha256:"), "Missing runtime image identity")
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
    container = "transferops-n8n-pilot-" + secrets.token_hex(6)
    created = False
    results: dict[str, object] = {}
    try:
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}", headers={"X-TransferOps-Token": token}, timeout=30
        ) as client:
            for _ in range(120):
                if server.poll() is not None:
                    raise RuntimeError("API server stopped during startup")
                try:
                    if client.get("/health", timeout=1).status_code == 200:
                        break
                except httpx.RequestError:
                    pass
                time.sleep(1)
            else:
                raise RuntimeError("Loopback API did not become ready")
            for split, count, alert_count, missing in (
                ("development", 6016, 330, 6000),
                ("validation", 2009, 101, 2000),
            ):
                reply = client.get(f"/v1/{split}/overview")
                reply.raise_for_status()
                overview = reply.json()
                require(overview["investigation_items"] == count, "Queue count mismatch")
                require(overview["corporate_action_alerts"] == alert_count, "Alert count mismatch")
                require(overview["missing_clock_evidence"] == missing, "Missing clock mismatch")
            require(client.get("/v1/locked/overview").status_code == 404, "Locked scope exposed")
            require(
                client.get(
                    "/v1/development/overview", headers={"X-TransferOps-Token": "invalid"}
                ).status_code
                == 401,
                "Authentication guard failed",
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
                "N8N_PERSONALIZATION_ENABLED=false",
                "-e",
                "N8N_LOG_LEVEL=info",
                "-e",
                "N8N_ENFORCE_SETTINGS_FILE_PERMISSIONS=true",
                image_id,
                "-e",
                "setInterval(()=>{}, 3600000)",
                env=env,
            )
            created = True
            version = docker("exec", container, "n8n", "--version")
            require(version.splitlines()[-1] == "3.5.6", "Unexpected n8n version")
            print(f"[PASS] Isolated n8n runtime: {version}", flush=True)
            # A real container-to-host connectivity check; never widen API binding on failure.
            docker(
                "exec",
                container,
                "node",
                "-e",
                "fetch(process.env.TRANSFEROPS_API_BASE+'/health')"
                ".then(r=>{if(!r.ok)process.exit(1)}).catch(()=>process.exit(1))",
            )
            print("[PASS] Container can reach loopback API via Docker Desktop", flush=True)
            for wf in WORKFLOWS:
                print(f"Importing and executing {wf}", flush=True)
                target = f"/home/node/{wf}.json"
                docker("cp", str(workflows / f"{wf}.json"), f"{container}:{target}")
                docker("exec", container, "n8n", "import:workflow", f"--input={target}")
                expected = {name: request(client, route) for name, route in plans[wf].items()}
                command = (
                    "exec",
                    container,
                    "n8n",
                    "execute",
                    f"--id=TransferOps0{wf}",
                    "--rawOutput",
                )
                first = verify_execution(docker(*command), expected)
                second = verify_execution(docker(*command), expected)
                require(first == second, "Workflow replay changed HTTP results")
                results[wf] = {
                    "node_hashes": first,
                    "successful_executions": 2,
                    "http_nodes_per_execution": len(first),
                }
                print(f"[PASS] {wf}: two real executions, {len(first)} HTTP nodes each", flush=True)
            # Deliberate bad-token failure. CLI exit status alone is not sufficient evidence.
            failed = subprocess.run(
                [
                    "docker",
                    "exec",
                    "-e",
                    "TRANSFEROPS_API_TOKEN",
                    container,
                    "n8n",
                    "execute",
                    "--id=TransferOps0WF03",
                    "--rawOutput",
                ],
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
                env={**env, "TRANSFEROPS_API_TOKEN": "invalid"},
            )
            error_text = failed.stdout + "\n" + failed.stderr
            error_payload = execution_payload(error_text)
            data = error_payload["data"]
            if not isinstance(data, dict):
                raise RuntimeError("Missing failure execution data")
            error = data["resultData"].get("error")
            require(
                bool(error) and "401" in json.dumps(error), "Expected HTTP 401 not demonstrated"
            )
            # Restore valid credentials and demonstrate deliberate manual recovery.
            expected = {name: request(client, route) for name, route in plans["WF03"].items()}
            restored = verify_execution(
                docker("exec", container, "n8n", "execute", "--id=TransferOps0WF03", "--rawOutput"),
                expected,
            )
            require(
                restored == verify_execution_hashes(results["WF03"]), "Recovery changed results"
            )
            print("[PASS] HTTP 401 workflow failure and manual authenticated recovery", flush=True)
            report = {
                "scope": "read_only_manual_n8n_pilot",
                "image": IMAGE,
                "image_id": image_id,
                "version": version,
                "workflows": results,
                "successful_executions": 7,
                "verified_http_responses": 20,
                "expected_auth_failures": 1,
                "manual_recoveries": 1,
                "locked_evaluated": False,
            }
            temp = receipt.with_suffix(".tmp")
            temp.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            temp.replace(receipt)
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
    print("ALL STAGE 8A REAL N8N PILOT CONTROLS PASSED", flush=True)


def verify_execution_hashes(value: object) -> object:
    if not isinstance(value, dict):
        raise ValueError("Missing prior execution")
    return value["node_hashes"]


if __name__ == "__main__":
    main()
