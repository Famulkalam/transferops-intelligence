"""Validate the remaining foundation specification and traceability."""

import argparse
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENARIO_FIELDS = (
    "scenario_id",
    "category",
    "severity",
    "implementation_stage",
    "rule_ids",
    "setup",
    "action",
    "expected_result",
    "closure_expectation",
    "status",
)
RISK_FIELDS = (
    "risk_id",
    "title",
    "severity",
    "owner_role",
    "prevention",
    "detection",
    "response",
    "scenario_ids",
    "rule_ids",
    "status",
)
GATE_FIELDS = (
    "gate_id",
    "title",
    "implementation_stage",
    "acceptance_threshold",
    "evidence_method",
    "scenario_ids",
    "rule_ids",
    "status",
)
TRACE_FIELDS = (
    "rule_id",
    "scenario_ids",
    "risk_ids",
    "gate_ids",
    "implementation_stages",
    "status",
)


def require(condition: bool, message: str) -> None:
    """Fail explicitly without depending on Python assertions."""
    if not condition:
        raise ValueError(message)


def read_rows(root: Path, name: str, fields: tuple[str, ...]) -> list[dict[str, str]]:
    """Read a strict nonempty configuration with exact ordered columns."""
    with (root / "configs" / name).open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        require(tuple(reader.fieldnames or ()) == fields, f"Invalid schema: {name}")
        rows = list(reader)
    require(bool(rows), f"Empty register: {name}")
    for number, row in enumerate(rows, start=2):
        require(set(row) == set(fields), f"Malformed row: {name}:{number}")
        require(
            all(
                isinstance(value, str) and bool(value) and value == value.strip()
                for value in row.values()
            ),
            f"Missing or untrimmed value: {name}:{number}",
        )
        require(row["status"] == "PLANNED", f"Unevidenced status: {name}:{number}")
    return rows


def sequential(rows: list[dict[str, str]], key: str, prefix: str, count: int) -> None:
    """Verify a unique ordered baseline ID population."""
    require(
        [row[key] for row in rows] == [f"{prefix}-{i:03d}" for i in range(1, count + 1)],
        f"Unexpected or duplicate {prefix} identifiers",
    )


def refs(value: str, allowed: set[str], label: str) -> set[str]:
    """Validate nonempty and unique foreign references."""
    parts = value.split(";")
    result = set(parts)
    require(
        bool(result) and result <= allowed and len(result) == len(parts),
        f"Invalid references: {label}",
    )
    return result


def validate(root: Path) -> dict[str, int]:
    """Check scenario coverage and all bidirectional register relationships."""
    rules_text = (root / "docs/business_rules.md").read_text(encoding="utf-8")
    rule_list = re.findall(r"^### (BR-\d{3})\s", rules_text, re.MULTILINE)
    require(rule_list == [f"BR-{i:03d}" for i in range(1, 41)], "Unexpected rule population")
    rule_ids = set(rule_list)
    scenarios = read_rows(root, "scenario_register.csv", SCENARIO_FIELDS)
    risks = read_rows(root, "risk_register.csv", RISK_FIELDS)
    gates = read_rows(root, "acceptance_criteria.csv", GATE_FIELDS)
    trace = read_rows(root, "requirements_traceability.csv", TRACE_FIELDS)
    sequential(scenarios, "scenario_id", "SCN", 101)
    sequential(risks, "risk_id", "RSK", 18)
    sequential(gates, "gate_id", "ACC", 20)
    sequential(trace, "rule_id", "BR", 40)
    scenario_ids = {r["scenario_id"] for r in scenarios}
    risk_ids = {r["risk_id"] for r in risks}
    gate_ids = {r["gate_id"] for r in gates}
    stages = {str(i) for i in range(1, 16)}
    categories = {
        "ELIGIBILITY",
        "DATA",
        "LIFECYCLE",
        "RECONCILIATION",
        "MATCHING",
        "REPLAY",
        "REVERSAL",
        "TEMPORAL",
        "CLOSURE",
        "DEADLINE",
        "CORPORATE_ACTION",
        "WORKFLOW",
        "AI",
        "SECURITY",
        "SIMULATION",
        "STRESS",
    }
    require({r["category"] for r in scenarios} == categories, "Missing scenario category")
    by_scenario: dict[str, set[str]] = {}
    for row in scenarios:
        sid = row["scenario_id"]
        require(row["severity"] in {"CRITICAL", "HIGH", "MEDIUM", "INFO"}, f"Bad severity: {sid}")
        require(row["implementation_stage"] in stages, f"Bad stage: {sid}")
        closure = row["closure_expectation"]
        require(
            closure in {"BLOCK", "REOPEN", "UNCHANGED", "NOT_APPLICABLE", "CLEAR_IF_GUARDS_PASS"},
            f"Bad closure expectation: {sid}",
        )
        require(
            not (row["severity"] == "CRITICAL" and closure == "CLEAR_IF_GUARDS_PASS"),
            f"Unsafe critical clearance expectation: {sid}",
        )
        by_scenario[sid] = refs(row["rule_ids"], rule_ids, sid)
    require(set().union(*by_scenario.values()) == rule_ids, "Unmapped business rules")
    related: dict[str, dict[str, set[str]]] = {}
    for label, records, key in (("risk", risks, "risk_id"), ("gate", gates, "gate_id")):
        covered: set[str] = set()
        index: dict[str, set[str]] = {}
        for row in records:
            rid = row[key]
            linked = refs(row["scenario_ids"], scenario_ids, rid)
            expected_rules = set().union(*(by_scenario[s] for s in linked))
            actual_rules = refs(row["rule_ids"], rule_ids, rid)
            require(actual_rules == expected_rules, f"Inconsistent rule mapping: {rid}")
            if label == "risk":
                require(row["severity"] in {"CRITICAL", "HIGH", "MEDIUM"}, f"Bad risk: {rid}")
            else:
                require(row["implementation_stage"] in stages, f"Bad gate stage: {rid}")
            index[rid] = actual_rules
            covered.update(linked)
        require(covered == scenario_ids, f"Scenarios missing {label} coverage")
        related[label] = index
    for row in trace:
        br = row["rule_id"]
        expected_s = {s for s, rules in by_scenario.items() if br in rules}
        expected_r = {r for r, rules in related["risk"].items() if br in rules}
        expected_g = {g for g, rules in related["gate"].items() if br in rules}
        require(
            refs(row["scenario_ids"], scenario_ids, br) == expected_s,
            f"Stale scenario trace: {br}",
        )
        require(refs(row["risk_ids"], risk_ids, br) == expected_r, f"Stale risk trace: {br}")
        require(refs(row["gate_ids"], gate_ids, br) == expected_g, f"Stale gate trace: {br}")
        expected_stages = {
            r["implementation_stage"] for r in scenarios if r["scenario_id"] in expected_s
        }
        require(
            refs(row["implementation_stages"], stages, br) == expected_stages,
            f"Stale stage trace: {br}",
        )
    plan = (root / "docs/foundation_validation_plan.md").read_text(encoding="utf-8")
    for heading in (
        "## Evaluation protocol",
        "## Evidence and stage gates",
        "## Stage 0.10 closure boundary",
    ):
        require(plan.count(heading) == 1, f"Missing or duplicate validation section: {heading}")
    return {
        "scenario families": len(scenarios),
        "critical scenario families": sum(r["severity"] == "CRITICAL" for r in scenarios),
        "risk controls": len(risks),
        "acceptance gates": len(gates),
        "business rules traced": len(trace),
    }


def main() -> None:
    """Run structural checks against the repository or an isolated fixture."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        counts = validate(args.root.resolve())
    except (ValueError, OSError, csv.Error) as error:
        raise SystemExit(f"[FAIL] {error}") from error
    for label, count in counts.items():
        print(f"[PASS] {label}: {count}")
    print("[PASS] All scenario, risk and gate links agree with the 40-rule traceability matrix")
    print("ALL FOUNDATION PLAN SPECIFICATION CONTROLS PASSED")


if __name__ == "__main__":
    main()
