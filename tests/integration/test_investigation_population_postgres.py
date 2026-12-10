"""Live evidence extraction from the existing accepted PostgreSQL assessment runs."""

import json
import os
from pathlib import Path

import pytest

from transferops.database.settings import make_engine
from transferops.intelligence.population import read_packets, render_report

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(os.environ.get("TRANSFEROPS_LIVE_DB") != "1", reason="Live DB opt-in")
@pytest.mark.parametrize("split,count", [("development", 6016), ("validation", 2009)])
def test_investigation_population(split: str, count: int) -> None:
    active = json.loads((ROOT / "data/generated/stage34b2/summary.json").read_text())
    engine = make_engine(ROOT)
    try:
        packets = read_packets(engine, split, active[split])
        assert len(packets) == count
        _, summary = render_report(packets)
        assert summary["items"] == count
        assert summary["financial_closure_authorised"] == 0
        assert summary["model_calls"] == 0
        with pytest.raises(ValueError):
            read_packets(engine, "locked", active[split])
    finally:
        engine.dispose()
