"""Produce deterministic monitoring reports for explicitly verified assessment runs."""

import argparse
import hashlib
import json
from pathlib import Path

from transferops.database.settings import make_engine
from transferops.operations.monitoring_report import (
    build_reports,
    load_actions,
    load_calendar,
    read_population,
    summarise,
    write_reports,
)

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data/generated/stage56")
    args = parser.parse_args()
    calendar_path = ROOT / "configs/monitoring_calendar.json"
    action_path = ROOT / "configs/synthetic_corporate_actions.csv"
    calendar = load_calendar(calendar_path)
    actions = load_actions(action_path)
    active = json.loads((ROOT / "data/generated/stage34b2/summary.json").read_text())
    result: dict[str, object] = {
        "scope": "synthetic_read_only_monitoring",
        "corporate_actions": len(actions),
        "locked_evaluated": False,
    }
    result["input_hashes"] = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (calendar_path, action_path)
    }
    engine = make_engine(ROOT)
    try:
        for split in ("development", "validation"):
            run = active[split]
            windows, legs, items = read_population(
                engine, split, run["run_id"], run["decision_hash"]
            )
            if (len(windows), len(legs), len(items)) != (
                run["transfers"],
                run["instructions"],
                run["investigation_items"],
            ):
                raise ValueError("Monitoring population mismatch")
            reports = build_reports(windows, legs, items, actions, calendar)
            summary = summarise(reports)
            if summary["severity"] != run["severity"]:
                raise ValueError("Investigation severity conservation failure")
            result[split] = {
                **summary,
                "run_id": run["run_id"],
                "instructions": len(legs),
                "report_hashes": write_reports(reports, args.output, split),
            }
    finally:
        engine.dispose()
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    (args.output / "summary.json").write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    print("ALL STAGE 5/6 MONITORING REPORT CONTROLS PASSED")


if __name__ == "__main__":
    main()
