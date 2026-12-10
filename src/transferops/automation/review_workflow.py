"""Explicitly authorised synthetic review plan and local evidence archive."""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from transferops.automation.verification import fingerprint

ACTOR = "SYNTHETIC-LOCAL-ANALYST"
ACTIONS = ("ACKNOWLEDGE", "ESCALATE")
COMMANDS = ("WF06-PILOT-ACK", "WF06-PILOT-ESCALATE")
NOTES = (
    "Synthetic acknowledgement of critical evidence for demo",
    "Synthetic escalation for independent financial investigation",
)
NAMES = ("Acknowledge investigation", "Escalate investigation")
WORKFLOW_ID = "TransferOpsWF06Pilot"


@dataclass(frozen=True)
class ReviewPlan:
    run_id: str
    item_id: str
    transfer_id: str

    def __post_init__(self) -> None:
        if any(not re.fullmatch(r"[0-9a-f]{64}", value) for value in (self.run_id, self.item_id)):
            raise ValueError("Invalid review identity")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.transfer_id):
            raise ValueError("Invalid transfer identity")

    @property
    def route(self) -> str:
        return f"/v1/validation/investigations/{self.item_id}/reviews"

    def body(self, index: int) -> dict[str, str]:
        return {
            "run_id": self.run_id,
            "command_id": COMMANDS[index],
            "action": ACTIONS[index],
            "note": NOTES[index],
        }

    def response(self, index: int, inserted: bool) -> dict[str, object]:
        return {
            "run_id": self.run_id,
            "item_id": self.item_id,
            "inserted": inserted,
            "action": ACTIONS[index],
            "financial_closure_authorised": False,
        }


def select_plan(queue: dict[str, object]) -> ReviewPlan:
    items = queue.get("items")
    if queue.get("total") != 771 or not isinstance(items, list) or len(items) != 1:
        raise ValueError("Unexpected validation critical queue")
    item = items[0]
    if not isinstance(item, dict) or item.get("severity") != "CRITICAL":
        raise ValueError("Critical investigation required")
    run_id, item_id, transfer_id = queue.get("run_id"), item.get("item_id"), item.get("transfer_id")
    if not isinstance(run_id, str) or not isinstance(item_id, str):
        raise ValueError("Missing review identity")
    if not isinstance(transfer_id, str):
        raise ValueError("Missing transfer identity")
    return ReviewPlan(run_id, item_id, transfer_id)


def workflow(plan: ReviewPlan) -> dict[str, object]:
    nodes: list[dict[str, object]] = [
        {
            "parameters": {},
            "id": str(uuid5(NAMESPACE_URL, WORKFLOW_ID + "/trigger")),
            "name": "Manual Trigger",
            "type": "n8n-nodes-base.manualTrigger",
            "typeVersion": 1,
            "position": [0, 0],
        }
    ]
    connections: dict[str, object] = {}
    previous = "Manual Trigger"
    for index, name in enumerate(NAMES):
        nodes.append(
            {
                "parameters": {
                    "method": "POST",
                    "url": '={{ $env.TRANSFEROPS_API_BASE + "' + plan.route + '" }}',
                    "sendHeaders": True,
                    "headerParameters": {
                        "parameters": [
                            {
                                "name": "X-TransferOps-Token",
                                "value": "={{ $env.TRANSFEROPS_API_TOKEN }}",
                            }
                        ]
                    },
                    "options": {"timeout": 30000},
                    "sendBody": True,
                    "contentType": "json",
                    "specifyBody": "json",
                    "jsonBody": json.dumps(plan.body(index)),
                },
                "id": str(uuid5(NAMESPACE_URL, WORKFLOW_ID + "/" + name)),
                "name": name,
                "type": "n8n-nodes-base.httpRequest",
                "typeVersion": 4.2,
                "position": [(index + 1) * 240, 0],
            }
        )
        connections[previous] = {"main": [[{"node": name, "type": "main", "index": 0}]]}
        previous = name
    return {
        "id": WORKFLOW_ID,
        "name": "WF06 - Authorised synthetic review pilot",
        "active": False,
        "nodes": nodes,
        "connections": connections,
        "settings": {"executionOrder": "v1"},
    }


def history_count(rows: list[tuple[object, ...]]) -> int:
    expected = [(i + 1, COMMANDS[i], ACTOR, ACTIONS[i], NOTES[i]) for i in range(2)]
    if len(rows) > 2 or rows != expected[: len(rows)]:
        raise ValueError("Unexpected existing review history; no mutation permitted")
    return len(rows)


def expected_responses(plan: ReviewPlan, initial: int) -> dict[str, object]:
    if initial not in (0, 1, 2):
        raise ValueError("Invalid initial review count")
    return {name: plan.response(i, initial <= i) for i, name in enumerate(NAMES)}


def archive_bytes(folder: Path, content: bytes) -> str:
    """Content-addressed local evidence, not a database of workflow attempts."""
    digest = hashlib.sha256(content).hexdigest()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (digest + ".json")
    try:
        with path.open("xb") as handle:
            handle.write(content)
    except FileExistsError:
        if path.read_bytes() != content:
            raise ValueError("Archived evidence differs from its fingerprint") from None
    return digest


def review_receipt(
    plan: ReviewPlan,
    initial: int,
    first: dict[str, str],
    replay: dict[str, str],
    prior: dict[str, str],
) -> dict[str, object]:
    for count, hashes in ((initial, first), (2, replay)):
        expected = {
            name: fingerprint(value) for name, value in expected_responses(plan, count).items()
        }
        if hashes != expected:
            raise ValueError("Unexpected verified response fingerprints")
    return {
        "scope": "synthetic_validation_review",
        "run_id": plan.run_id,
        "item_id": plan.item_id,
        "transfer_id": plan.transfer_id,
        "initial_reviews": initial,
        "final_reviews": 2,
        "new_reviews": 2 - initial,
        "successful_workflow_executions": 2,
        "replay_new_reviews": 0,
        "financial_closure_authorised": False,
        "first_node_hashes": first,
        "replay_node_hashes": replay,
        "prior_receipt_hashes": prior,
    }
