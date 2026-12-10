"""Live persistence, idempotent replay and SQL guard tests on the synthetic database."""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from transferops.database.settings import make_engine
from transferops.operations.persistence import run

ROOT = Path(__file__).resolve().parents[2]
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.environ.get("TRANSFEROPS_LIVE_DB") != "1", reason="Live DB opt-in"),
]


def test_persisted_population_and_replay() -> None:
    engine = make_engine(ROOT)
    try:
        first = run(engine, ROOT)
        with ThreadPoolExecutor(max_workers=2) as pool:
            a_future = pool.submit(run, engine, ROOT)
            b_future = pool.submit(run, engine, ROOT)
            second = a_future.result()
            assert second == b_future.result()
        third = run(engine, ROOT, verify_only=True)
        assert second == third
        expected = {"development": (6000, 19919, 6016), "validation": (2000, 6738, 2009)}
        for split, (transfers, instructions, queue) in expected.items():
            a, b = first[split], second[split]
            assert isinstance(a, dict) and isinstance(b, dict)
            assert a["run_id"] == b["run_id"]
            assert b["inserted"] is False
            assert (b["transfers"], b["instructions"], b["investigation_items"]) == (
                transfers,
                instructions,
                queue,
            )
            assert b["closure_authorised"] == 0
    finally:
        engine.dispose()


def test_sql_financial_guards() -> None:
    engine = make_engine(ROOT)
    try:
        run(engine, ROOT)
        with engine.connect() as conn, conn.begin():
            for sql in (
                "UPDATE ops_development.instruction_assessments SET residual_cross=99999999999",
                "UPDATE ops_validation.transfer_assessments SET closure_authorised=true",
            ):
                with pytest.raises(IntegrityError), conn.begin_nested():
                    conn.execute(text(sql))
            assert (
                conn.execute(
                    text("""SELECT count(*) FROM ops_validation.transfer_assessments
                WHERE closure_authorised""")
                ).scalar_one()
                == 0
            )
    finally:
        engine.dispose()


def test_run_and_audit_atomic_rollback() -> None:
    engine = make_engine(ROOT)
    marker = uuid4().hex * 2
    try:
        with pytest.raises(IntegrityError), engine.begin() as conn:
            conn.execute(
                text("""INSERT INTO ops_validation.assessment_runs
                (run_id,input_hash,decision_hash,engine_hash,policy_hash)
                VALUES (:id,:id,:id,:id,:id)"""),
                {"id": marker},
            )
            conn.execute(
                text("""INSERT INTO ops_validation.assessment_audit
                (run_id,event,payload) VALUES (:id,'INVALID','{}'::jsonb)"""),
                {"id": marker},
            )
        with engine.connect() as conn:
            assert (
                conn.execute(
                    text("""SELECT count(*) FROM ops_validation.assessment_runs
                WHERE run_id=:id"""),
                    {"id": marker},
                ).scalar_one()
                == 0
            )
    finally:
        engine.dispose()
