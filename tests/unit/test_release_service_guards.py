"""Exercise actual scope loading against separately created monitoring fixtures."""

import hashlib
import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from sqlalchemy import Engine

from transferops.api import service
from transferops.operations.monitoring import Item, Leg, TransferWindow
from transferops.operations.monitoring_report import (
    build_reports,
    load_actions,
    load_calendar,
    summarise,
    write_reports,
)

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    "case,expected",
    [
        ("valid", ""),
        ("locked", "Unsupported monitoring scope"),
        ("config", "Monitoring configuration changed"),
        ("run", "Active run changed"),
        ("population", "Active population changed"),
        ("summary", "Monitoring summary changed"),
        ("hash", "Monitoring report fingerprint changed"),
    ],
)
def test_scope_loader_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, expected: str
) -> None:
    configs = tmp_path / "configs"
    configs.mkdir()
    names = ("monitoring_calendar.json", "synthetic_corporate_actions.csv")
    for name in names:
        shutil.copyfile(ROOT / "configs" / name, configs / name)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    windows = [TransferWindow("T", start, start + timedelta(days=2), "INVEST", "INVEST")]
    legs = [Leg("I", "T", "SYN", "MISSING_INTERNAL_POSTING")]
    items = [Item("Q", "T", "I", "MISSING_INTERNAL_POSTING", "CRITICAL")]
    reports = build_reports(
        windows, legs, items, load_actions(configs / names[1]), load_calendar(configs / names[0])
    )
    active: dict[str, dict[str, object]] = {}
    accepted: dict[str, object] = {
        "locked_evaluated": case == "locked",
        "input_hashes": {
            name: hashlib.sha256((configs / name).read_bytes()).hexdigest() for name in names
        },
    }
    for split in ("development", "validation"):
        active[split] = {
            "run_id": "a" * 64,
            "decision_hash": "b" * 64,
            "transfers": 1,
            "instructions": 1,
            "investigation_items": 2 if case == "population" else 1,
        }
        summary = summarise(reports)
        accepted[split] = {
            **summary,
            "transfers": 2 if case == "summary" else 1,
            "run_id": "c" * 64 if case == "run" else "a" * 64,
            "report_hashes": {} if case == "hash" else write_reports(reports, tmp_path, split),
        }
    for stage, content in (("stage34b2", active), ("stage56", accepted)):
        path = tmp_path / "data/generated" / stage / "summary.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(content))
    if case == "config":
        with (configs / names[0]).open("a") as handle:
            handle.write("\n")
    read = MagicMock(return_value=(windows, legs, items))
    monkeypatch.setattr(service, "read_population", read)
    engine = MagicMock(spec=Engine)
    if expected:
        with pytest.raises(ValueError, match=expected):
            service.load_scopes(tmp_path, engine)
    else:
        scopes = service.load_scopes(tmp_path, engine)
        assert set(scopes) == {"development", "validation"}
        assert scopes["development"].reports == reports
        assert read.call_count == 2
        operations = service.Operations(engine, scopes, tmp_path)
        with pytest.raises(KeyError):
            operations.scope("locked")
        engine.begin.assert_not_called()
    if case in {"locked", "config", "run"}:
        read.assert_not_called()
