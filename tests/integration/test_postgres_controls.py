"""Live PostgreSQL constraints, rollback, idempotent import and round-trip tests."""

import os
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import IntegrityError

from transferops.database.repository import load, verify
from transferops.database.settings import make_engine

ROOT = Path(__file__).resolve().parents[2]
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.environ.get("TRANSFEROPS_LIVE_DB") != "1", reason="Live DB opt-in"),
]


@pytest.fixture
def engine() -> Iterator[Engine]:
    value = make_engine(ROOT)
    try:
        yield value
    finally:
        value.dispose()


def reject(connection: Connection, sql: str) -> None:
    with pytest.raises(IntegrityError), connection.begin_nested():
        connection.execute(text(sql))


def test_database_constraints(engine: Engine) -> None:
    with engine.connect() as conn, conn.begin():
        reject(
            conn,
            """UPDATE ops_development.instructions SET expected_value=0
            WHERE instruction_id=(SELECT min(instruction_id) FROM ops_development.instructions)""",
        )
        reject(
            conn,
            """UPDATE ops_development.instructions SET expected_value=1.001
            WHERE instruction_id=(SELECT min(instruction_id) FROM ops_development.instructions
                                  WHERE asset_type='CASH')""",
        )
        reject(
            conn,
            """UPDATE ops_development.instructions SET expected_value=1.5
            WHERE instruction_id=(SELECT min(instruction_id) FROM ops_development.instructions
                                  WHERE asset_type<>'CASH')""",
        )
        reject(
            conn,
            """UPDATE ops_development.instructions SET expected_value='NaN'::numeric
            WHERE instruction_id=(SELECT min(instruction_id) FROM ops_development.instructions)""",
        )
        reject(
            conn,
            """UPDATE ops_development.instructions SET transfer_id='missing'
            WHERE instruction_id=(SELECT min(instruction_id) FROM ops_development.instructions)""",
        )
        reject(
            conn,
            """UPDATE ops_development.raw_evidence SET value=-abs(value)
            WHERE delivery_id=(SELECT min(delivery_id) FROM ops_development.raw_evidence
                               WHERE stream='settlement_events')""",
        )
        reject(
            conn,
            """INSERT INTO ops_development.canonical_events
            SELECT * FROM ops_development.canonical_events LIMIT 1""",
        )
        reject(
            conn,
            """INSERT INTO ops_development.raw_evidence
            SELECT * FROM ops_development.raw_evidence LIMIT 1""",
        )
        reject(
            conn,
            """UPDATE ops_development.canonical_events SET payload_hash=repeat('f',64)
            WHERE first_delivery_id=(SELECT min(first_delivery_id)
                                     FROM ops_development.canonical_events)""",
        )


def test_atomic_rollback(engine: Engine) -> None:
    marker = "stage2-rollback-test-owner"
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(text("INSERT INTO ops_validation.clients VALUES (:id,true)"), {"id": marker})
        conn.execute(text("INSERT INTO ops_validation.clients VALUES (:id,true)"), {"id": marker})
    with engine.connect() as conn:
        count = conn.execute(
            text("SELECT count(*) FROM ops_validation.clients WHERE client_id=:id"),
            {"id": marker},
        ).scalar_one()
        assert count == 0


def test_replay_concurrent_and_roundtrip(engine: Engine) -> None:
    before = verify(engine, ROOT)
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(load, engine, ROOT)
        second = executor.submit(load, engine, ROOT)
        assert first.result() == second.result() == before
    assert verify(engine, ROOT) == before
    assert sum(x["transfers"] for x in before.values()) == 8000
    assert sum(x["replayed_deliveries"] for x in before.values()) > 0
