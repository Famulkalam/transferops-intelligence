"""Persist baseline assessments without posting funds or authorising closure."""

import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from sqlalchemy import Connection, Engine, text

from transferops.database.contracts import SPLITS, Tables, read_population
from transferops.database.repository import LOCK_ID, verify_population
from transferops.operations.batch import assess_tables
from transferops.operations.reconciliation import CRITICAL


def encode(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str, allow_nan=False)


def digest(value: object) -> str:
    return hashlib.sha256(encode(value).encode()).hexdigest()


def string(row: dict[str, object], name: str) -> str:
    value = row[name]
    if not isinstance(value, str) or not value:
        raise ValueError(f"Invalid string field: {name}")
    return value


def amount(row: dict[str, object], name: str) -> Decimal:
    value = row[name]
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError(f"Invalid financial amount: {name}")
    return value


@dataclass(frozen=True)
class Snapshot:
    run_id: str
    metadata: dict[str, str]
    transfers: list[dict[str, object]]
    instructions: list[dict[str, object]]
    items: list[dict[str, object]]
    audit: dict[str, object]


def make_snapshot(
    split: str,
    input_hash: str,
    engine_hash: str,
    policy_hash: str,
    instructions: list[dict[str, object]],
    transfers: list[dict[str, object]],
) -> Snapshot:
    if split not in SPLITS:
        raise ValueError("Unsupported operational split")
    metadata = {"input_hash": input_hash, "engine_hash": engine_hash, "policy_hash": policy_hash}
    if any(len(h) != 64 or any(c not in "0123456789abcdef" for c in h) for h in metadata.values()):
        raise ValueError("Invalid run fingerprint")
    run_id = digest([split, metadata])
    transfers = sorted(transfers, key=lambda row: string(row, "transfer_id"))
    instructions = sorted(instructions, key=lambda row: string(row, "instruction_id"))
    transfer_ids = {string(row, "transfer_id") for row in transfers}
    instruction_ids = {string(row, "instruction_id") for row in instructions}
    if (
        not transfers
        or not instructions
        or len(transfer_ids) != len(transfers)
        or len(instruction_ids) != len(instructions)
    ):
        raise ValueError("Empty or duplicate assessment population")
    by_transfer: Counter[str] = Counter()
    matched: Counter[str] = Counter()
    items: list[dict[str, object]] = []

    def item(tid: str, iid: str | None, reason: str, severity: str) -> None:
        items.append(
            {
                "run_id": run_id,
                "item_id": digest([run_id, tid, iid, reason]),
                "transfer_id": tid,
                "instruction_id": iid,
                "reason": reason,
                "severity": severity,
            }
        )

    for row in instructions:
        tid = string(row, "transfer_id")
        iid = string(row, "instruction_id")
        outcome = string(row, "outcome")
        if tid not in transfer_ids:
            raise ValueError("Orphan instruction assessment")
        by_transfer[tid] += 1
        e, x, i = (amount(row, key) for key in ("expected", "external", "internal"))
        actual = tuple(
            amount(row, key)
            for key in (
                "residual_external",
                "residual_internal",
                "residual_cross",
            )
        )
        if e <= 0 or x < 0 or i < 0 or actual != (e - x, e - i, x - i):
            raise ValueError("Financial residual conservation failure")
        if outcome not in CRITICAL | {
            "MATCHED",
            "AWAITING_SETTLEMENT",
            "PARTIALLY_SETTLED",
            "OVERDUE_PARTIAL",
            "OVERDUE_NO_SETTLEMENT",
        }:
            raise ValueError("Unsupported baseline outcome")
        if row["financial_match"] is not (outcome == "MATCHED"):
            raise ValueError("Inconsistent financial match flag")
        if outcome == "MATCHED":
            if not e == x == i or row["issues"]:
                raise ValueError("Unsafe match")
            matched[tid] += 1
        else:
            severity = (
                "CRITICAL"
                if outcome in CRITICAL
                else "MONITOR"
                if outcome in {"AWAITING_SETTLEMENT", "PARTIALLY_SETTLED"}
                else "HIGH"
            )
            item(tid, iid, outcome, severity)
    for row in transfers:
        tid = string(row, "transfer_id")
        if (
            row["instruction_count"] != by_transfer[tid]
            or not by_transfer[tid]
            or row["all_instructions_matched"] is not (matched[tid] == by_transfer[tid])
        ):
            raise ValueError("Transfer aggregation mismatch")
        if row["financial_closure_authorised"] is not False:
            raise ValueError("Closure not supported by baseline evidence")
        status = string(row, "eligibility")
        if status not in {"ELIGIBLE_IN_PRINCIPLE", "REVIEW", "REJECT"}:
            raise ValueError("Unknown eligibility decision")
        if status != "ELIGIBLE_IN_PRINCIPLE":
            item(tid, None, "ELIGIBILITY_" + status, "REVIEW")
    items.sort(key=lambda row: string(row, "item_id"))
    metadata["decision_hash"] = digest([transfers, instructions, items])
    audit: dict[str, object] = {
        "transfers": len(transfers),
        "instructions": len(instructions),
        "investigation_items": len(items),
        "severity": dict(Counter(str(r["severity"]) for r in items)),
        "decision_hash": metadata["decision_hash"],
        "closure_authorised": 0,
    }
    return Snapshot(run_id, metadata, transfers, instructions, items, audit)


def project_rows(snapshot: Snapshot) -> dict[str, list[dict[str, object]]]:
    run_id = snapshot.run_id
    transfer_rows = [
        {
            "run_id": run_id,
            "transfer_id": row["transfer_id"],
            "eligibility": row["eligibility"],
            "all_matched": row["all_instructions_matched"],
            "closure_authorised": False,
            "payload": encode(row),
        }
        for row in snapshot.transfers
    ]
    keys = (
        "instruction_id",
        "expected",
        "external",
        "internal",
        "residual_external",
        "residual_internal",
        "residual_cross",
        "outcome",
        "financial_match",
    )
    instruction_rows = [
        {**{key: row[key] for key in keys}, "run_id": run_id, "payload": encode(row)}
        for row in snapshot.instructions
    ]
    return {
        "assessment_runs": [{"run_id": run_id, **snapshot.metadata}],
        "transfer_assessments": transfer_rows,
        "instruction_assessments": instruction_rows,
        "investigation_items": snapshot.items,
        "assessment_audit": [
            {"run_id": run_id, "event": "ASSESSMENT_PERSISTED", "payload": encode(snapshot.audit)}
        ],
    }


def schema_for(split: str) -> str:
    if split not in SPLITS:
        raise ValueError("Unsupported operational split")
    return SPLITS[split]


def verify_snapshot(conn: Connection, split: str, snapshot: Snapshot) -> None:
    schema = schema_for(split)
    for table, expected in project_rows(snapshot).items():
        if not expected:
            actual_count = conn.execute(
                text(f"SELECT count(*) FROM {schema}.{table} WHERE run_id=:run_id"),
                {"run_id": snapshot.run_id},
            ).scalar_one()
            if actual_count:
                raise ValueError(f"Unexpected persisted items: {table}")
            continue
        fields = tuple(expected[0])
        columns = ", ".join(fields)
        rows = conn.execute(
            text(f"SELECT {columns} FROM {schema}.{table} WHERE run_id=:run_id"),
            {"run_id": snapshot.run_id},
        ).mappings()
        actual = [dict(row) for row in rows]
        for row in actual:
            if "payload" in row:
                row["payload"] = encode(row["payload"])
        # Use equality for NUMERIC values, not text formatting of their scale.
        if Counter(tuple(row[k] for k in fields) for row in actual) != Counter(
            tuple(row[k] for k in fields) for row in expected
        ):
            raise ValueError(f"Assessment round-trip mismatch: {split}.{table}")


def persist_snapshot(conn: Connection, split: str, snapshot: Snapshot) -> bool:
    """Caller owns transaction and lock; no hidden commits. True means new run."""
    schema = schema_for(split)
    present = conn.execute(
        text(f"SELECT decision_hash FROM {schema}.assessment_runs WHERE run_id=:run_id"),
        {"run_id": snapshot.run_id},
    ).scalar_one_or_none()
    if present is not None:
        if present != snapshot.metadata["decision_hash"]:
            raise ValueError("Conflicting assessment replay")
        verify_snapshot(conn, split, snapshot)
        return False
    for table, rows in project_rows(snapshot).items():
        if not rows:
            continue
        fields = ", ".join(rows[0])
        params = ", ".join(
            "CAST(:payload AS JSONB)" if key == "payload" else f":{key}" for key in rows[0]
        )
        statement = text(f"INSERT INTO {schema}.{table} ({fields}) VALUES ({params})")
        for start in range(0, len(rows), 1000):
            conn.execute(statement, rows[start : start + 1000])
    verify_snapshot(conn, split, snapshot)
    return True


def run(engine: Engine, root: Path, *, verify_only: bool = False) -> dict[str, object]:
    """Recompute from the accepted database in one transaction across both splits."""
    policy = root / "configs/transfer_eligibility.csv"
    engine_dir = Path(__file__).resolve().parent
    engine_hash = digest(
        [
            hashlib.sha256((engine_dir / name).read_bytes()).hexdigest()
            for name in ("batch.py", "lifecycle.py", "reconciliation.py", "persistence.py")
        ]
    )
    policy_hash = hashlib.sha256(policy.read_bytes()).hexdigest()
    result: dict[str, object] = {}
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": LOCK_ID})
        revision = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        if revision not in {"0002_ops_cases", "0003_ops_journal"}:
            raise ValueError("Persistent assessment migration is not installed")
        for split, schema in SPLITS.items():
            population = read_population(root, split)
            # Lock source tables to prevent a concurrent write during verification and assessment.
            tables_to_lock = (
                "clients",
                "providers",
                "accounts",
                "instruments",
                "transfers",
                "instructions",
                "source_positions",
                "raw_evidence",
                "canonical_events",
                "import_receipt",
            )
            qualified = ", ".join(f"{schema}.{name}" for name in tables_to_lock)
            conn.execute(text(f"LOCK TABLE {qualified} IN SHARE MODE"))
            verify_population(conn, population)
            tables: Tables = {}
            for name in (
                "accounts",
                "instruments",
                "transfers",
                "instructions",
                "source_positions",
                "canonical_evidence",
            ):
                tables[name] = [
                    dict(row)
                    for row in conn.execute(text(f"SELECT * FROM {schema}.{name}")).mappings()
                ]
            instructions, transfers = assess_tables(tables, policy)
            snapshot = make_snapshot(
                split,
                population.operational_hash,
                engine_hash,
                policy_hash,
                instructions,
                transfers,
            )
            if verify_only:
                verify_snapshot(conn, split, snapshot)
                inserted = False
            else:
                inserted = persist_snapshot(conn, split, snapshot)
            result[split] = {**snapshot.audit, "run_id": snapshot.run_id, "inserted": inserted}
        if hashlib.sha256(policy.read_bytes()).hexdigest() != policy_hash:
            raise ValueError("Policy changed during run")
    return result
