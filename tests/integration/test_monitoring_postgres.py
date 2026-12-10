"""The monitoring query must isolate active assessment runs from historical ones."""

import json
import os
from pathlib import Path

import pytest

from transferops.database.settings import make_engine
from transferops.operations.monitoring_report import (
    build_reports,
    load_actions,
    load_calendar,
    read_population,
    summarise,
)

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(os.environ.get("TRANSFEROPS_LIVE_DB") != "1", reason="Live DB opt-in")
@pytest.mark.parametrize("split", ["development", "validation"])
def test_monitoring_active_run(split: str) -> None:
    active = json.loads((ROOT / "data/generated/stage34b2/summary.json").read_text())[split]
    engine = make_engine(ROOT)
    try:
        windows, legs, items = read_population(
            engine, split, active["run_id"], active["decision_hash"]
        )
        assert len(legs) == active["instructions"]
        reports = build_reports(
            windows,
            legs,
            items,
            load_actions(ROOT / "configs/synthetic_corporate_actions.csv"),
            load_calendar(ROOT / "configs/monitoring_calendar.json"),
        )
        summary = summarise(reports)
        assert summary["transfers"] == active["transfers"]
        assert summary["investigation_items"] == active["investigation_items"]
        assert summary["severity"] == active["severity"]
        assert summary["missing_clock_evidence"] == active["transfers"]
        with pytest.raises(ValueError, match="Assessment identity mismatch"):
            read_population(engine, split, active["run_id"], "wrong")
    finally:
        engine.dispose()
