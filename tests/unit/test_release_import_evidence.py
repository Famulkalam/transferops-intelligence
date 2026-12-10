"""First-import transaction orchestration and fail-closed evidence identity checks."""

from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from sqlalchemy import Connection, Engine

from transferops.database import repository
from transferops.database.contracts import SPLITS, Population, Row, Tables
from transferops.intelligence.evidence import build_packet


def test_first_import_writes_both_receipts_and_verifies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tables: Tables = {table: [{"identity": table}] for table in repository.ORDER}
    populations = {
        split: Population(split, digest * 64, tables)
        for split, digest in (("development", "a"), ("validation", "b"))
    }
    # SQL execution is mocked: the test checks orchestration, not PostgreSQL DDL.
    engine = MagicMock(spec=Engine)
    conn = engine.begin.return_value.__enter__.return_value
    response = MagicMock()
    response.scalar_one_or_none.return_value = None
    response.scalar_one.return_value = 0
    conn.execute.return_value = response
    insert = MagicMock()
    verify = MagicMock(side_effect=[{"transfers": 1}, {"transfers": 2}])
    monkeypatch.setattr(repository, "read_population", lambda root, split: populations[split])
    monkeypatch.setattr(repository, "insert_rows", insert)
    monkeypatch.setattr(repository, "verify_population", verify)
    assert repository.load(engine, tmp_path) == {
        "development": {"transfers": 1},
        "validation": {"transfers": 2},
    }
    assert insert.call_count == 2 * len(repository.ORDER)
    assert [(call.args[1], call.args[2]) for call in insert.call_args_list] == [
        (SPLITS[split], table) for split in populations for table in repository.ORDER
    ]
    queries = [str(call.args[0]) for call in conn.execute.call_args_list]
    assert queries[0].startswith("SELECT pg_advisory_xact_lock")
    receipts = [call for call in conn.execute.call_args_list if "INSERT INTO" in str(call.args[0])]
    assert len(receipts) == 2
    assert [call.args[1] for call in receipts] == [{"digest": "a" * 64}, {"digest": "b" * 64}]
    assert [call.args[1] for call in verify.call_args_list] == list(populations.values())
    assert engine.begin.call_count == 1
    assert engine.begin.return_value.__exit__.call_args.args == (None, None, None)


def test_roundtrip_rejects_non_decimal_evidence() -> None:
    tables: Tables = {table: [{"identity": table}] for table in repository.ORDER}
    raw: Row = {
        "delivery_id": "D-1",
        "stream": "settlement_events",
        "instrument_id": "SYN-001",
        "currency": None,
        "direction": "INBOUND",
        "value": "100",
    }
    tables["raw_evidence"] = [raw]
    tables["canonical_events"] = [{"first_delivery_id": "D-1"}]
    population = Population("development", "a" * 64, tables)
    conn = MagicMock(spec=Connection)
    receipt = MagicMock()
    receipt.scalar_one_or_none.return_value = population.operational_hash
    # Simulate a matching row-level readback with an invalid typed value.
    responses: list[object] = [receipt]
    responses.extend([tuple(row.values()) for row in tables[table]] for table in repository.ORDER)
    conn.execute.side_effect = responses
    with pytest.raises(ValueError, match="Non-Decimal evidence"):
        repository.verify_population(conn, population)
    assert conn.execute.call_count == 1 + len(repository.ORDER)


def evidence_row() -> dict[str, object]:
    return {
        "run_id": "a" * 64,
        "item_id": "b" * 64,
        "decision_hash": "c" * 64,
        "transfer_id": "T-001",
        "reason": "MISSING_INTERNAL_POSTING",
        "severity": "CRITICAL",
        "eligibility": "ELIGIBLE_IN_PRINCIPLE",
        "closure_authorised": False,
        "transfer_payload": {
            "transfer_id": "T-001",
            "eligibility": "ELIGIBLE_IN_PRINCIPLE",
            "eligibility_reasons": [],
        },
        "instruction_id": "I-001",
        "leg_transfer_id": "T-001",
        "outcome": "MISSING_INTERNAL_POSTING",
        "financial_match": False,
        "instruction_payload": {
            "instruction_id": "I-001",
            "transfer_id": "T-001",
            "outcome": "MISSING_INTERNAL_POSTING",
            "evidence_ids": ["delivery-001"],
            "issues": [],
        },
        "asset_type": "EQUITY",
        "currency": None,
        "instrument_id": "SYN-001",
        "expected": Decimal(100),
        "external": Decimal(100),
        "internal": Decimal(0),
        "residual_external": Decimal(0),
        "residual_internal": Decimal(100),
        "residual_cross": Decimal(100),
    }


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"transfer_id": ""}, "Missing string: transfer_id"),
        ({"eligibility": "UNKNOWN"}, "Unknown eligibility"),
        ({"transfer_payload": {"transfer_id": "OTHER"}}, "Transfer assessment identity"),
        (
            {"transfer_payload": {"transfer_id": "T-001", "eligibility": "REVIEW"}},
            "Eligibility evidence mismatch",
        ),
        ({"instruction_id": None}, "Eligibility investigation mismatch"),
        ({"instruction_payload": {"instruction_id": "OTHER"}}, "Instruction assessment identity"),
        ({"asset_type": "CASH", "currency": "GBP"}, "Invalid cash identity"),
    ],
)
def test_packet_rejects_inconsistent_evidence(change: dict[str, object], message: str) -> None:
    original = evidence_row()
    packet = build_packet("validation", original)
    with pytest.raises(ValueError, match=message):
        build_packet("validation", {**original, **change})
    assert build_packet("validation", original) == packet
