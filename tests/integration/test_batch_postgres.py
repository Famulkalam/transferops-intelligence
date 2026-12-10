"""Run the actual batch adapter under pytest coverage on both accepted populations."""

import os
from collections import Counter
from pathlib import Path

import pytest

from transferops.database.settings import make_engine
from transferops.operations.batch import assess_tables, read_tables

ROOT = Path(__file__).resolve().parents[2]
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.environ.get("TRANSFEROPS_LIVE_DB") != "1", reason="Live DB opt-in"),
]


@pytest.mark.parametrize(
    "split,counts,expected_matches",
    [
        ("development", (6000, 19919), 16095),
        ("validation", (2000, 6738), 5494),
    ],
)
def test_live_batch(split: str, counts: tuple[int, int], expected_matches: int) -> None:
    engine = make_engine(ROOT)
    try:
        tables = read_tables(engine, split)
        with pytest.raises(ValueError, match="Only development and validation"):
            read_tables(engine, "locked")
        decisions, transfers = assess_tables(tables, ROOT / "configs/transfer_eligibility.csv")
        assert (len(transfers), len(decisions)) == counts
        outcomes = Counter(str(row["outcome"]) for row in decisions)
        assert outcomes["MATCHED"] == expected_matches
        assert all(row["financial_closure_authorised"] is False for row in transfers)
        assert len({row["instruction_id"] for row in decisions}) == counts[1]
        assert assess_tables(tables, ROOT / "configs/transfer_eligibility.csv") == (
            decisions,
            transfers,
        )
    finally:
        engine.dispose()
