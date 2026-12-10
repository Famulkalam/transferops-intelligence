"""Read-only, population-conserving evidence extraction from verified assessment runs."""

import os
import tempfile
from collections import Counter
from collections.abc import Mapping
from pathlib import Path

from sqlalchemy import Engine, text

from transferops.intelligence.evidence import (
    Packet,
    baseline_proposal,
    build_packet,
    encode,
    identity,
    string,
    validate_proposal,
)

SCHEMAS = {"development": "ops_development", "validation": "ops_validation"}
EXPECTED = {"development": 6016, "validation": 2009}


def read_packets(
    engine: Engine,
    split: str,
    scope: Mapping[str, object],
) -> list[Packet]:
    if split not in SCHEMAS:
        raise ValueError("Unsupported operational split")
    schema = SCHEMAS[split]
    run, decision = (identity(scope, name) for name in ("run_id", "decision_hash"))
    with engine.connect() as conn, conn.begin():
        conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        params = {"run": run}
        stored = conn.execute(
            text(f"SELECT decision_hash FROM {schema}.assessment_runs WHERE run_id=:run"), params
        ).scalar_one()
        if stored != decision:
            raise ValueError("Assessment decision identity mismatch")
        rows = conn.execute(
            text(f"""
            SELECT q.run_id,q.item_id,q.transfer_id,q.instruction_id,q.reason,q.severity,
                   t.eligibility,t.closure_authorised,t.payload AS transfer_payload,
                   i.transfer_id AS leg_transfer_id,i.asset_type,i.instrument_id,i.currency,
                   a.expected,a.external,a.internal,a.residual_external,a.residual_internal,
                   a.residual_cross,a.outcome,a.financial_match,a.payload AS instruction_payload
            FROM {schema}.investigation_items q
            JOIN {schema}.transfer_assessments t
              ON t.run_id=q.run_id AND t.transfer_id=q.transfer_id
            LEFT JOIN {schema}.instructions i ON i.instruction_id=q.instruction_id
            LEFT JOIN {schema}.instruction_assessments a
              ON a.run_id=q.run_id AND a.instruction_id=q.instruction_id
            WHERE q.run_id=:run ORDER BY q.item_id
        """),
            params,
        ).mappings()
        packets = [build_packet(split, {**dict(row), "decision_hash": decision}) for row in rows]
    count = len(packets)
    if count != EXPECTED[split] or count != scope.get("investigation_items"):
        raise ValueError("Investigation population not conserved")
    data = [packet.data() for packet in packets]
    if len({string(row, "item_id") for row in data}) != count:
        raise ValueError("Duplicate investigation identity")
    if dict(Counter(string(row, "severity") for row in data)) != scope.get("severity"):
        raise ValueError("Severity population not conserved")
    return packets


def render_report(packets: list[Packet]) -> tuple[str, dict[str, object]]:
    ordered = sorted(packets, key=lambda packet: string(packet.data(), "item_id"))
    if not ordered or len({packet.packet_id for packet in ordered}) != len(ordered):
        raise ValueError("Empty or repeated evidence packets")
    rows = []
    counts: Counter[str] = Counter()
    for packet in ordered:
        advice = validate_proposal(packet, baseline_proposal(packet))
        counts[string(advice, "action")] += 1
        rows.append(
            encode(
                {
                    "packet_id": packet.packet_id,
                    "evidence": packet.data(),
                    "baseline_advice": advice,
                    "mode": "deterministic_baseline",
                }
            )
        )
    return "\n".join(rows) + "\n", {
        "items": len(rows),
        "actions": dict(counts),
        "financial_closure_authorised": 0,
        "model_calls": 0,
    }


def preserve(path: Path, content: str, verify_only: bool) -> None:
    if path.exists():
        if path.read_bytes() != content.encode():
            raise ValueError(f"Existing report differs: {path.name}")
        return
    if verify_only:
        raise ValueError(f"Missing accepted report: {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(content.encode())
            handle.flush()
            os.fsync(handle.fileno())
            try:
                os.link(temporary, path)
            except FileExistsError:
                if path.read_bytes() != content.encode():
                    raise ValueError(f"Concurrent report differs: {path.name}") from None
        finally:
            temporary.unlink(missing_ok=True)
