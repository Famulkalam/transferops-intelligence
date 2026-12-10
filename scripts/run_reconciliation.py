"""Run the read-only Stage 3/4A baseline and evaluate after decisions are frozen."""

import argparse
import csv
import hashlib
import json
import time
from collections import Counter
from decimal import Decimal
from pathlib import Path

from transferops.database.settings import make_engine
from transferops.operations.batch import assess_tables, read_tables
from transferops.operations.reconciliation import CRITICAL

ROOT = Path(__file__).resolve().parents[1]


def write_report(path: Path, rows: list[dict[str, object]]) -> str:
    if not rows:
        raise ValueError("Empty report")
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evaluate(report: Path, label_path: Path, expected_hash: str) -> dict[str, object]:
    """Evaluation-only path. Called after both operational reports have been saved."""
    if hashlib.sha256(label_path.read_bytes()).hexdigest() != expected_hash:
        raise ValueError("Evaluation file hash changed")
    with report.open(newline="", encoding="utf-8") as file:
        predictions = list(csv.DictReader(file))
    with label_path.open(newline="", encoding="utf-8") as file:
        labels = list(csv.DictReader(file))
    observed = {r["instruction_id"]: r for r in predictions}
    truth = {r["instruction_id"]: r for r in labels}
    if (
        len(observed) != len(predictions)
        or len(truth) != len(labels)
        or set(observed) != set(truth)
    ):
        raise ValueError("Evaluation identity mismatch")
    bad_residual = bad_outcome = incorrect_match = critical_total = critical_detected = 0
    outcomes: Counter[str] = Counter()
    errors: list[str] = []
    for iid, expected in truth.items():
        result = observed[iid]
        outcome = expected["expected_outcome"]
        actual = result["outcome"]
        outcomes[actual] += 1
        pairs = (
            ("external", "expected_external"),
            ("internal", "expected_internal"),
            ("residual_external", "expected_residual_external"),
            ("residual_internal", "expected_residual_internal"),
            ("residual_cross", "expected_residual_cross"),
        )
        if any(Decimal(result[a]) != Decimal(expected[b]) for a, b in pairs):
            bad_residual += 1
            errors.append(f"{iid}: residual")
        if actual != outcome:
            bad_outcome += 1
            errors.append(f"{iid}: {outcome} != {actual}")
        if result["financial_match"] == "True" and outcome != "MATCHED":
            incorrect_match += 1
        if outcome in CRITICAL:
            critical_total += 1
            critical_detected += int(actual in CRITICAL)
    summary: dict[str, object] = {
        "instructions": len(truth),
        "outcomes": dict(sorted(outcomes.items())),
        "residual_errors": bad_residual,
        "outcome_errors": bad_outcome,
        "incorrect_financial_matches": incorrect_match,
        "critical_cases": critical_total,
        "critical_detected": critical_detected,
        "error_examples": errors[:20],
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    root = args.root.resolve()
    output = root / "data/generated/stage34a"
    output.mkdir(parents=True, exist_ok=True)
    engine = make_engine(root)
    summary: dict[str, object] = {}
    hashes: dict[str, str] = {}
    try:
        for split in ("development", "validation"):
            start = time.perf_counter()
            tables = read_tables(engine, split)
            instructions, transfers = assess_tables(
                tables, root / "configs/transfer_eligibility.csv"
            )
            for suffix, rows in (("instructions", instructions), ("transfers", transfers)):
                name = f"{split}_{suffix}.csv"
                hashes[name] = write_report(output / name, rows)
            summary[split] = {
                "transfers": len(transfers),
                "instructions": len(instructions),
                "eligible": dict(Counter(str(r["eligibility"]) for r in transfers)),
                "all_instructions_matched": sum(
                    r["all_instructions_matched"] is True for r in transfers
                ),
                "closures_authorised": sum(
                    r["financial_closure_authorised"] is True for r in transfers
                ),
                "read_and_assess_seconds": time.perf_counter() - start,
            }
    finally:
        engine.dispose()
    # No labels were read in the operational decision path above.
    (output / "decision_hashes.json").write_text(json.dumps(hashes, indent=2) + "\n")
    evaluation: dict[str, object] = {}
    failed = False
    for split in ("development", "validation"):
        base = root / "data/generated/stage1" / split
        manifest = json.loads((base / "manifest.json").read_text())
        report = output / f"{split}_instructions.csv"
        if hashlib.sha256(report.read_bytes()).hexdigest() != hashes[report.name]:
            raise ValueError("Decision report changed before evaluation")
        metrics = evaluate(
            report, base / "evaluation/labels.csv", manifest["sha256"]["evaluation/labels.csv"]
        )
        evaluation[split] = metrics
        failed |= any(
            metrics[name] != 0
            for name in ("residual_errors", "outcome_errors", "incorrect_financial_matches")
        )
        failed |= metrics["critical_detected"] != metrics["critical_cases"]
    result = {
        "scope": "stage34a_explicit_reference_baseline",
        "operational": summary,
        "evaluation": evaluation,
        "locked_evaluated": False,
        "decision_hashes": hashes,
    }
    (output / "summary.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    if failed:
        raise RuntimeError("Baseline reference evaluation failed; preserve reports for review")
    print("ALL STAGE 3/4A BASELINE RECONCILIATION CONTROLS PASSED")


if __name__ == "__main__":
    main()
