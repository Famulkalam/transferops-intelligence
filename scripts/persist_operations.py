"""Persist or verify operational assessments; no labels or locked input."""

import argparse
import json
from pathlib import Path

from transferops.database.settings import make_engine
from transferops.operations.persistence import run

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    engine = make_engine(ROOT)
    try:
        summary = run(engine, ROOT, verify_only=args.verify_only)
    finally:
        engine.dispose()
    output = ROOT / "data/generated/stage34b2"
    output.mkdir(parents=True, exist_ok=True)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    print("ALL PERSISTENT ASSESSMENT ROUND-TRIP CONTROLS PASSED")


if __name__ == "__main__":
    main()
