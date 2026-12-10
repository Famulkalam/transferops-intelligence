"""Run-scoped read-only monitoring; no financial or lifecycle writes."""

import csv
import hashlib
import json
from collections import Counter
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import Engine, text

from transferops.operations.monitoring import (
    Action,
    Calendar,
    Item,
    Leg,
    TransferWindow,
    action_alerts,
    evaluate_deadline,
    rank_items,
    route_policy,
)

SCHEMAS = {"development": "ops_development", "validation": "ops_validation"}


def load_calendar(path: Path) -> Calendar:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["region"] != "England and Wales" or data["version"] != "EW-2026-2027-v1":
        raise ValueError("Unexpected calendar version")
    calendar = Calendar(
        date.fromisoformat(data["start"]),
        date.fromisoformat(data["end"]),
        frozenset(date.fromisoformat(day) for day in data["holidays"]),
    )
    if len(calendar.holidays) != 16:
        raise ValueError("Calendar population mismatch")
    for day in calendar.holidays:
        calendar.check(day)
    return calendar


def load_actions(path: Path) -> list[Action]:
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    actions = [
        Action(
            row["action_id"],
            row["instrument_id"],
            row["kind"],
            datetime.fromisoformat(row["announced"]),
            datetime.fromisoformat(row["effective"]),
            datetime.fromisoformat(row["received"]),
        )
        for row in rows
    ]
    if len(actions) != 200:
        raise ValueError("Synthetic corporate action count mismatch")
    return actions


def build_reports(
    windows: list[TransferWindow],
    legs: list[Leg],
    items: list[Item],
    actions: list[Action],
    calendar: Calendar,
) -> dict[str, list[dict[str, object]]]:
    alerts = action_alerts(windows, legs, actions)
    ranked = rank_items(items, windows, alerts)
    deadlines: list[dict[str, object]] = []
    for window in sorted(windows, key=lambda row: row.transfer_id):
        policy = route_policy(window.source_type, window.destination_type)
        decision = evaluate_deadline(policy, calendar, window.observed, None)
        # Request receipt is not the validated request/manager-instruction clock.
        deadlines.append(
            {
                "transfer_id": window.transfer_id,
                "policy_id": policy.policy_id,
                "classification": policy.classification,
                "request_age_days": window.age,
                "observation_at": window.observed.isoformat(),
                "official_due": decision.due,
                "clock_status": decision.status,
            }
        )
    queue: list[dict[str, object]] = []
    for row in ranked:
        queue.append(
            {
                **asdict(row.item),
                "rank": row.rank,
                "age_days": row.age_days,
                "linked_action_count": row.linked_action_count,
                "rationale": row.rationale,
            }
        )
    return {
        "deadlines": deadlines,
        "corporate_action_alerts": [asdict(row) for row in alerts],
        "ranked_investigations": queue,
    }


def read_population(
    engine: Engine,
    split: str,
    run_id: str,
    decision_hash: str,
) -> tuple[list[TransferWindow], list[Leg], list[Item]]:
    if split not in SCHEMAS:
        raise ValueError("Unsupported monitoring split")
    schema = SCHEMAS[split]
    params = {"run_id": run_id}
    with engine.connect() as conn, conn.begin():
        conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        stored = conn.execute(
            text(f"SELECT decision_hash FROM {schema}.assessment_runs WHERE run_id=:run_id"), params
        ).scalar_one()
        if stored != decision_hash:
            raise ValueError("Assessment identity mismatch")
        windows = [
            TransferWindow(*row)
            for row in conn.execute(
                text(f"""
            SELECT t.transfer_id, t.requested_at, t.observation_at,
                   a.account_type, b.account_type
            FROM {schema}.transfers t
            JOIN {schema}.accounts a ON a.account_id=t.source_account_id
            JOIN {schema}.accounts b ON b.account_id=t.destination_account_id
            JOIN {schema}.transfer_assessments r ON r.transfer_id=t.transfer_id
            WHERE r.run_id=:run_id
        """),
                params,
            )
        ]
        legs = [
            Leg(*row)
            for row in conn.execute(
                text(f"""
            SELECT i.instruction_id, i.transfer_id, i.instrument_id, r.outcome
            FROM {schema}.instructions i
            JOIN {schema}.instruction_assessments r ON r.instruction_id=i.instruction_id
            WHERE r.run_id=:run_id
        """),
                params,
            )
        ]
        items = [
            Item(*row)
            for row in conn.execute(
                text(f"""
            SELECT item_id, transfer_id, instruction_id, reason, severity
            FROM {schema}.investigation_items WHERE run_id=:run_id
        """),
                params,
            )
        ]
    return windows, legs, items


def summarise(reports: dict[str, list[dict[str, object]]]) -> dict[str, object]:
    return {
        "transfers": len(reports["deadlines"]),
        "missing_clock_evidence": sum(row["official_due"] is None for row in reports["deadlines"]),
        "corporate_action_alerts": len(reports["corporate_action_alerts"]),
        "action_affected_transfers": len(
            {row["transfer_id"] for row in reports["corporate_action_alerts"]}
        ),
        "investigation_items": len(reports["ranked_investigations"]),
        "severity": dict(Counter(str(row["severity"]) for row in reports["ranked_investigations"])),
    }


def write_reports(
    reports: dict[str, list[dict[str, object]]],
    output: Path,
    split: str,
) -> dict[str, str]:
    hashes: dict[str, str] = {}
    output.mkdir(parents=True, exist_ok=True)
    for name, rows in sorted(reports.items()):
        path = output / f"{split}_{name}.csv"
        with path.open("w", encoding="utf-8", newline="") as handle:
            if rows:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
        hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes
