"""Produce and replay all run-scoped advisory evidence, with no external model calls."""

import argparse
import hashlib
import json
from pathlib import Path

from transferops.database.settings import make_engine
from transferops.intelligence.population import preserve, read_packets, render_report

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    active = json.loads((ROOT / "data/generated/stage34b2/summary.json").read_text())
    monitoring = json.loads((ROOT / "data/generated/stage56/summary.json").read_text())
    if monitoring["locked_evaluated"] is not False:
        raise ValueError("Unsupported monitoring scope")
    output = ROOT / "data/generated/stage9a"
    result: dict[str, object] = {
        "scope": "deterministic_advisory_baseline",
        "locked_evaluated": False,
        "model_calls": 0,
    }
    engine = make_engine(ROOT)
    try:
        for split in ("development", "validation"):
            if (
                active[split]["run_id"] != monitoring[split]["run_id"]
                or monitoring[split]["missing_clock_evidence"] != active[split]["transfers"]
            ):
                raise ValueError("Unexpected baseline or clock-evidence scope")
            packets = read_packets(engine, split, active[split])
            content, summary = render_report(packets)
            preserve(output / f"{split}_evidence.jsonl", content, args.verify_only)
            result[split] = {
                **summary,
                "run_id": active[split]["run_id"],
                "decision_hash": active[split]["decision_hash"],
                "report_hash": hashlib.sha256(content.encode()).hexdigest(),
            }
    finally:
        engine.dispose()
    content = json.dumps(result, indent=2, sort_keys=True) + "\n"
    preserve(output / "summary.json", content, args.verify_only)
    print(content, end="")
    print("ALL STAGE 9A READ-ONLY EVIDENCE AND ADVISORY BASELINE CONTROLS PASSED")


if __name__ == "__main__":
    main()
