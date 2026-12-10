"""Live journal/review tests; all test mutations rolled back."""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import NoResultFound

from transferops.database.settings import make_engine
from transferops.operations.journal import Command, append, read_history, register
from transferops.operations.persistence import encode
from transferops.operations.review import record_review

ROOT = Path(__file__).resolve().parents[2]
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("TRANSFEROPS_LIVE_DB") != "1",
        reason="Live DB opt-in",
    ),
]


def test_journal_replay_and_rollback() -> None:
    engine = make_engine(ROOT)
    case_id = f"TEST-{uuid4().hex}"
    try:
        with engine.connect() as conn:
            tx = conn.begin()
            try:
                register(conn, case_id, "SECURITY", ROOT)
                command = Command("DOCUMENT", document_id=f"{case_id}-DOC")
                created, result = append(conn, case_id, "C1", command, ROOT)
                replay, same = append(conn, case_id, "C1", command, ROOT)
                assert created and not replay and encode(result) == encode(same)
                with pytest.raises(ValueError, match="Conflicting command"):
                    append(conn, case_id, "C1", Command("INVALID"), ROOT)
                assert read_history(conn, case_id, ROOT)[1] == [command]
                with pytest.raises(ValueError, match="Conflicting case"):
                    register(conn, case_id, "CASH", ROOT)
            finally:
                tx.rollback()
        with engine.begin() as conn, pytest.raises(NoResultFound):
            read_history(conn, case_id, ROOT)
    finally:
        engine.dispose()


def test_review_existing_investigation_and_rollback() -> None:
    engine = make_engine(ROOT)
    try:
        with engine.connect() as conn:
            tx = conn.begin()
            try:
                run_id, item_id = conn.execute(
                    text("""SELECT run_id,item_id
                    FROM ops_development.investigation_items
                    WHERE severity='CRITICAL' ORDER BY run_id,item_id LIMIT 1""")
                ).one()
                args = (conn, "development", str(run_id), str(item_id))
                assert record_review(*args, "C1", "SYN-ANALYST", "ACKNOWLEDGE", "Test review")
                assert not record_review(*args, "C1", "SYN-ANALYST", "ACKNOWLEDGE", "Test review")
                with pytest.raises(ValueError, match="Conflicting"):
                    record_review(*args, "C1", "SYN-ANALYST", "ACKNOWLEDGE", "Changed note")
                assert record_review(*args, "C2", "SYN-ANALYST", "ESCALATE", "Investigate")
                with pytest.raises(ValueError, match="closure"):
                    record_review(*args, "C3", "SYN-ANALYST", "RESOLVE", "Unsafe")
                with pytest.raises(ValueError, match="progress"):
                    record_review(*args, "C3", "SYN-ANALYST", "ACKNOWLEDGE", "Unsafe")
            finally:
                tx.rollback()
    finally:
        engine.dispose()


def test_concurrent_demo_replay() -> None:
    engine = make_engine(ROOT)
    case_id = "DEMO-CASH-001"
    command = Command("DOCUMENT", document_id=f"{case_id}-DOC")

    def replay() -> bool:
        with engine.begin() as conn:
            created, _ = append(conn, case_id, "3", command, ROOT)
            return created

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: replay(), range(2)))
        assert results == [False, False]
        with engine.begin() as conn:
            assert len(read_history(conn, case_id, ROOT)[1]) == 3
    finally:
        engine.dispose()
