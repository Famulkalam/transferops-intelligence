"""Verify real n8n execution payloads without trusting process exit status alone."""

import hashlib
import json
from itertools import pairwise
from pathlib import Path

BASE = '={{ $env.TRANSFEROPS_API_BASE + "'
TOKEN = "={{ $env.TRANSFEROPS_API_TOKEN }}"
WORKFLOWS = ("WF03", "WF04", "WF07")


def fingerprint(value: object) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def plan(path: Path) -> dict[str, str]:
    workflow = json.loads(path.read_text(encoding="utf-8"))
    if workflow["active"] is not False or workflow["id"] != "TransferOps0" + path.stem:
        raise ValueError("Unexpected workflow identity or activation")
    nodes = workflow["nodes"]
    if nodes[0]["type"] != "n8n-nodes-base.manualTrigger":
        raise ValueError("Unexpected trigger")
    routes: dict[str, str] = {}
    for previous, node in pairwise(nodes):
        params = node["parameters"]
        url = params["url"]
        if (
            node["type"] != "n8n-nodes-base.httpRequest"
            or params["method"] != "GET"
            or not url.startswith(BASE)
            or not url.endswith('" }}')
            or params["headerParameters"]["parameters"]
            != [{"name": "X-TransferOps-Token", "value": TOKEN}]
        ):
            raise ValueError("Unexpected HTTP node")
        route = url[len(BASE) : -4]
        if not route.startswith(("/v1/development/", "/v1/validation/")):
            raise ValueError("Non-operational route")
        if node["name"] in routes:
            raise ValueError("Duplicate node")
        if workflow["connections"][previous["name"]] != {
            "main": [[{"node": node["name"], "type": "main", "index": 0}]]
        }:
            raise ValueError("Unexpected workflow edge")
        routes[node["name"]] = route
    if not routes or len(workflow["connections"]) != len(routes):
        raise ValueError("Incomplete workflow")
    return routes


def execution_payload(stdout: str) -> dict[str, object]:
    decoder = json.JSONDecoder()
    candidates: list[dict[str, object]] = []
    index = 0
    while (start := stdout.find("{", index)) >= 0:
        try:
            value, end = decoder.raw_decode(stdout[start:])
        except json.JSONDecodeError:
            index = start + 1
            continue
        index = start + end
        if (
            isinstance(value, dict)
            and isinstance(value.get("data"), dict)
            and "resultData" in value["data"]
        ):
            candidates.append(value)
    if len(candidates) != 1:
        raise ValueError("No unique n8n execution result")
    return candidates[0]


def verify_execution(stdout: str, expected: dict[str, object]) -> dict[str, str]:
    payload = execution_payload(stdout)
    data = payload["data"]
    if not isinstance(data, dict):
        raise ValueError("Missing execution data")
    result = data["resultData"]
    if result.get("error") or payload.get("finished") is not True:
        raise ValueError("Workflow did not finish successfully")
    if payload.get("status") not in (None, "success"):
        raise ValueError("Unexpected execution status")
    run_data = result["runData"]
    hashes: dict[str, str] = {}
    for name, reference in expected.items():
        attempts = run_data.get(name, [])
        if len(attempts) != 1 or attempts[0].get("error"):
            raise ValueError(f"Missing or failed HTTP node: {name}")
        items = attempts[0]["data"]["main"][0]
        if len(items) != 1 or fingerprint(items[0]["json"]) != fingerprint(reference):
            raise ValueError(f"HTTP response mismatch: {name}")
        hashes[name] = fingerprint(reference)
    if set(run_data) != set(expected) | {"Manual Trigger"}:
        raise ValueError("Unexpected executed nodes")
    return hashes
