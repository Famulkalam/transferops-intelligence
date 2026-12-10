"""Real PostgreSQL intake tests, with test mutations rolled back."""

import os
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text

from transferops.automation.intake import Delivery, submit
from transferops.database.settings import make_engine
from transferops.operations.journal import read_history

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(os.environ.get("TRANSFEROPS_LIVE_DB") != "1", reason="Live DB opt-in")
def test_intake_replay_and_rollback() -> None:
    engine = make_engine(ROOT)
    case = f"TEST-{uuid4().hex}"
    external = Delivery(
        command_id="external-1",
        source_event_id="external-event-1",
        stream="settlement_events",
        quantity="100",
    )
    internal = Delivery(
        command_id="internal-1",
        source_event_id="internal-event-1",
        stream="custody_movements",
        quantity="100",
    )
    try:
        with engine.connect() as conn:
            transaction = conn.begin()
            try:
                created, first = submit(conn, case, external, ROOT)
                assert created and first["state"] == "IN_SETTLEMENT"
                replay, _ = submit(conn, case, external, ROOT)
                assert not replay
                created, final = submit(conn, case, internal, ROOT)
                assert created and final["state"] == "RECONCILED"
                with pytest.raises(ValueError, match="Conflicting command"):
                    submit(conn, case, external.model_copy(update={"quantity": "99"}), ROOT)
                assert len(read_history(conn, case, ROOT)[1]) == 2
            finally:
                transaction.rollback()
        with engine.begin() as conn:
            assert (
                conn.execute(
                    text("SELECT case_id FROM ops_pilot.cases WHERE case_id=:id"), {"id": case}
                ).one_or_none()
                is None
            )
    finally:
        engine.dispose()
