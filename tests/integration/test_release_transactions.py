"""Real PostgreSQL first-write and review guard tests, always rolled back."""

import json
import os
from contextlib import nullcontext
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text

from transferops.api.service import Operations, Scope
from transferops.database.settings import make_engine
from transferops.operations.persistence import make_snapshot, persist_snapshot, verify_snapshot

ROOT = Path(__file__).resolve().parents[2]
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.environ.get("TRANSFEROPS_LIVE_DB") != "1", reason="Live DB opt-in"),
]


def test_new_assessment_write_and_corruption_rollback() -> None:
    engine = make_engine(ROOT)
    try:
        with engine.connect() as conn:
            tx = conn.begin()
            try:
                tid, iid, expected = conn.execute(
                    text("""SELECT transfer_id,instruction_id,expected_value
                    FROM ops_validation.instructions ORDER BY instruction_id LIMIT 1""")
                ).one()
                instructions: list[dict[str, object]] = [
                    {
                        "instruction_id": iid,
                        "transfer_id": tid,
                        "expected": expected,
                        "external": expected,
                        "internal": expected,
                        "outcome": "MATCHED",
                        "residual_external": Decimal(0),
                        "residual_internal": Decimal(0),
                        "residual_cross": Decimal(0),
                        "financial_match": True,
                        "issues": (),
                    }
                ]
                transfers: list[dict[str, object]] = [
                    {
                        "transfer_id": tid,
                        "instruction_count": 1,
                        "all_instructions_matched": True,
                        "eligibility": "ELIGIBLE_IN_PRINCIPLE",
                        "financial_closure_authorised": False,
                    }
                ]
                snapshot = make_snapshot(
                    "validation", uuid4().hex * 2, "a" * 64, "b" * 64, instructions, transfers
                )
                assert snapshot.items == []
                assert persist_snapshot(conn, "validation", snapshot)
                assert not persist_snapshot(conn, "validation", snapshot)
                with pytest.raises(ValueError, match="Conflicting assessment replay"):
                    persist_snapshot(
                        conn,
                        "validation",
                        replace(
                            snapshot, metadata={**snapshot.metadata, "decision_hash": "f" * 64}
                        ),
                    )
                conn.execute(
                    text("""UPDATE ops_validation.assessment_audit
                    SET payload='{}'::jsonb WHERE run_id=:run"""),
                    {"run": snapshot.run_id},
                )
                with pytest.raises(ValueError, match="Assessment round-trip mismatch"):
                    verify_snapshot(conn, "validation", snapshot)
            finally:
                tx.rollback()
        with engine.connect() as conn:
            assert (
                conn.execute(
                    text("""SELECT count(*) FROM ops_validation.assessment_runs
                WHERE run_id=:run"""),
                    {"run": snapshot.run_id},
                ).scalar_one()
                == 0
            )
    finally:
        engine.dispose()


def test_actual_review_service_transaction_and_guards(tmp_path: Path) -> None:
    active = json.loads((ROOT / "data/generated/stage34b2/summary.json").read_text())
    run_id = active["validation"]["run_id"]
    decision_hash = active["validation"]["decision_hash"]
    path = tmp_path / "data/generated/stage34b2/summary.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(active))
    engine = make_engine(ROOT)
    command = "RELEASE-" + uuid4().hex
    try:
        with engine.connect() as conn:
            tx = conn.begin()
            try:
                item = conn.execute(
                    text("""SELECT q.item_id
                    FROM ops_validation.investigation_items q WHERE q.run_id=:run
                    AND NOT EXISTS (SELECT 1 FROM ops_validation.investigation_reviews v
                    WHERE v.run_id=q.run_id AND v.item_id=q.item_id)
                    ORDER BY q.item_id LIMIT 1"""),
                    {"run": run_id},
                ).scalar_one()
                # The real SQL executes on this connection; the outer test owns rollback.
                bound = MagicMock(spec=Engine)
                bound.begin.side_effect = lambda: nullcontext(conn)
                scope = Scope(run_id, decision_hash, {}, {})
                service = Operations(bound, {"validation": scope}, tmp_path)
                assert service.review("validation", run_id, item, command, "ACKNOWLEDGE", "Test")
                assert not service.review(
                    "validation", run_id, item, command, "ACKNOWLEDGE", "Test"
                )
                with pytest.raises(KeyError, match="Investigation not found"):
                    service.review("validation", run_id, "missing", command, "ACKNOWLEDGE", "Test")
                bad = Operations(
                    bound, {"validation": replace(scope, decision_hash="f" * 64)}, tmp_path
                )
                with pytest.raises(ValueError, match="Assessment identity mismatch"):
                    bad.review("validation", run_id, item, command, "ACKNOWLEDGE", "Test")
                active["validation"]["run_id"] = "f" * 64
                path.write_text(json.dumps(active))
                with pytest.raises(ValueError, match="Active run changed"):
                    service.review("validation", run_id, item, command, "ACKNOWLEDGE", "Test")
            finally:
                tx.rollback()
        with engine.connect() as conn:
            assert (
                conn.execute(
                    text("""SELECT count(*) FROM ops_validation.investigation_reviews
                WHERE command_id=:command"""),
                    {"command": command},
                ).scalar_one()
                == 0
            )
    finally:
        engine.dispose()
