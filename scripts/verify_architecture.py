"""Verify architecture configuration and document consistency."""

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

STATES = {
    "REQUESTED",
    "VALIDATING",
    "AWAITING_PROVIDER",
    "ACCEPTED",
    "IN_SETTLEMENT",
    "PARTIALLY_SETTLED",
    "RECONCILED",
    "COMPLETED",
    "REJECTED",
    "CANCELLED",
}

EXPECTED_EDGES = {
    ("REQUESTED", "VALIDATING"),
    ("REQUESTED", "CANCELLED"),
    ("VALIDATING", "AWAITING_PROVIDER"),
    ("VALIDATING", "REJECTED"),
    ("VALIDATING", "CANCELLED"),
    ("AWAITING_PROVIDER", "ACCEPTED"),
    ("AWAITING_PROVIDER", "REJECTED"),
    ("AWAITING_PROVIDER", "CANCELLED"),
    ("ACCEPTED", "IN_SETTLEMENT"),
    ("ACCEPTED", "CANCELLED"),
    ("IN_SETTLEMENT", "PARTIALLY_SETTLED"),
    ("IN_SETTLEMENT", "RECONCILED"),
    ("PARTIALLY_SETTLED", "RECONCILED"),
    ("PARTIALLY_SETTLED", "IN_SETTLEMENT"),
    ("RECONCILED", "COMPLETED"),
    ("RECONCILED", "IN_SETTLEMENT"),
    ("COMPLETED", "IN_SETTLEMENT"),
}


def require(condition: bool, message: str) -> None:
    """Fail explicitly if an architecture control is violated."""
    if not condition:
        raise RuntimeError(f"[FAIL] {message}")

    print(f"[PASS] {message}")


def read_rows(
    relative_path: str,
    fields: tuple[str, ...],
) -> list[dict[str, str]]:
    """Validate CSV structure before returning policy rows."""
    with (ROOT / relative_path).open(
        encoding="utf-8",
        newline="",
    ) as file:
        reader = csv.DictReader(file)

        require(
            tuple(reader.fieldnames or ()) == fields,
            f"Correct schema: {relative_path}",
        )

        rows = list(reader)

    for index, row in enumerate(rows, start=2):
        if set(row) != set(fields):
            raise RuntimeError(f"Invalid CSV fields at {relative_path}:{index}")

        for field in fields:
            value = row.get(field)

            if not value or value != value.strip():
                raise RuntimeError(f"Invalid value at {relative_path}:{index}: {field}")

    require(bool(rows), f"Non-empty configuration: {relative_path}")

    return rows


def get_rule_ids() -> set[str]:
    """Load business rule identifiers."""
    text = (ROOT / "docs/business_rules.md").read_text(encoding="utf-8")

    return set(re.findall(r"^### (BR-\d{3})\s", text, re.MULTILINE))


def verify_references(
    rows: list[dict[str, str]],
    rule_ids: set[str],
) -> None:
    """Validate business rule references."""
    for row in rows:
        references = row["rule_ids"].split(";")

        if not references or not set(references) <= rule_ids:
            raise RuntimeError(f"Unknown business rule: {row}")

        if len(references) != len(set(references)):
            raise RuntimeError(f"Duplicate business rule: {row}")

    require(True, "Business rule references valid")


def verify_lifecycle(rule_ids: set[str]) -> None:
    """Validate the proposed lifecycle transition graph."""
    print()
    print("===== LIFECYCLE CONTROLS =====")

    rows = read_rows(
        "configs/lifecycle_transitions.csv",
        (
            "transition_id",
            "from_state",
            "to_state",
            "event",
            "guard",
            "rule_ids",
        ),
    )

    require(
        [row["transition_id"] for row in rows] == [f"TRN-{number:03d}" for number in range(1, 18)],
        "17 unique lifecycle transition identifiers",
    )

    verify_references(rows, rule_ids)

    edges = {(row["from_state"], row["to_state"]) for row in rows}

    require(len(edges) == len(rows), "No duplicate lifecycle edges")
    require(edges == EXPECTED_EDGES, "Expected lifecycle graph")

    states = {state for edge in edges for state in edge}

    require(states == STATES, "All ten lifecycle states represented")

    event_keys = {(row["from_state"], row["event"]) for row in rows}

    require(
        len(event_keys) == len(rows),
        "No ambiguous state-event transitions",
    )

    reachable = {"REQUESTED"}

    while True:
        expanded = reachable | {target for source, target in edges if source in reachable}

        if expanded == reachable:
            break

        reachable = expanded

    require(reachable == STATES, "All lifecycle states reachable")

    require(
        all(source not in {"REJECTED", "CANCELLED"} for source, _ in edges),
        "Rejected and cancelled states have no silent progression",
    )

    financial_guards = {row["guard"] for row in rows if row["to_state"] == "RECONCILED"}

    require(
        financial_guards == {"ALL_FINANCIAL_CONTROLS_VALID"},
        "Financial reconciliation guard enforced in specification",
    )

    completion = [row for row in rows if row["to_state"] == "COMPLETED"]

    require(
        len(completion) == 1
        and completion[0]["from_state"] == "RECONCILED"
        and completion[0]["guard"] == "ALL_ADMINISTRATIVE_CONTROLS_VALID",
        "Administrative completion requires financial reconciliation",
    )

    cancellations = [row for row in rows if row["to_state"] == "CANCELLED"]

    require(
        all(row["guard"] == "CANCELLATION_ELIGIBLE" for row in cancellations),
        "All cancellation transitions require route eligibility",
    )

    reopenings = [
        row
        for row in rows
        if row["from_state"] in {"RECONCILED", "COMPLETED"} and row["to_state"] == "IN_SETTLEMENT"
    ]

    require(
        len(reopenings) == 2
        and all(
            row["event"] == "CLOSURE_INVALIDATED" and row["guard"] == "MATERIAL_NEW_EVIDENCE"
            for row in reopenings
        ),
        "Material evidence can invalidate previous closure",
    )


def verify_workflows(rule_ids: set[str]) -> None:
    """Verify the initial n8n workflow specifications."""
    print()
    print("===== WORKFLOW CONTROLS =====")

    rows = read_rows(
        "configs/workflow_registry.csv",
        (
            "workflow_id",
            "name",
            "trigger",
            "primary_operation",
            "output",
            "idempotency_scope",
            "failure_action",
            "rule_ids",
        ),
    )

    require(
        [row["workflow_id"] for row in rows] == [f"WF-{number:02d}" for number in range(1, 9)],
        "Eight unique workflow identifiers",
    )

    verify_references(rows, rule_ids)

    expected_operations = {
        "WF-01": "RECONCILE",
        "WF-02": "INGEST_EVENT",
        "WF-03": "MONITOR_DEADLINES",
        "WF-04": "MONITOR_CORPORATE_ACTIONS",
        "WF-05": "ASSESS_EXCEPTION",
        "WF-06": "RECORD_REVIEW",
        "WF-07": "GENERATE_REPORT",
        "WF-08": "RECOVER_WORKFLOW",
    }

    observed_operations = {row["workflow_id"]: row["primary_operation"] for row in rows}

    require(
        observed_operations == expected_operations,
        "Expected workflow responsibilities",
    )

    by_id = {row["workflow_id"]: row for row in rows}

    require(
        by_id["WF-02"]["trigger"] == "WEBHOOK",
        "Counterparty webhook workflow configured",
    )

    require(
        by_id["WF-05"]["failure_action"] == "FALLBACK_OR_HUMAN_REVIEW",
        "AI workflow has deterministic fallback or review",
    )

    require(
        by_id["WF-06"]["trigger"] == "AUTHORISED_EVENT",
        "Human review requires authorised event",
    )

    require(
        by_id["WF-08"]["failure_action"] == "DEAD_LETTER_REVIEW",
        "Exhausted retries enter investigation",
    )

    require(
        all(row["idempotency_scope"] for row in rows),
        "All workflows have proposed idempotency scopes",
    )


def verify_documents() -> None:
    """Verify architecture and logical entity documentation."""
    print()
    print("===== ARCHITECTURE DOCUMENT CONTROLS =====")

    architecture = (ROOT / "docs/architecture.md").read_text(encoding="utf-8")

    required_headings = (
        "## 5. Idempotency and conflicting evidence",
        "## 6. Transaction boundaries and concurrency",
        "## 7. Financial representation",
        "## 8. Temporal consistency",
        "## 9. Matching architecture",
        "## 10. Reconciliation outcomes",
        "## 11. Lifecycle and closure",
        "## 12. Security and authority",
        "## 15. Failure handling",
    )

    require(
        all(architecture.count(heading) == 1 for heading in required_headings),
        "Required architecture control sections established",
    )

    dictionary = (ROOT / "docs/data_dictionary.md").read_text(encoding="utf-8")

    entities = re.findall(
        r"^\| ([a-z][a-z_]+) \| ([a-z][a-z_]+) \|",
        dictionary,
        re.MULTILINE,
    )

    require(len(entities) == 26, "26 logical data entities")

    names = {name for name, _ in entities}

    require(len(names) == 26, "Unique logical entity names")

    expected_entities = {
        "clients",
        "counterparties",
        "accounts",
        "instruments",
        "instrument_identifiers",
        "position_snapshots",
        "cash_snapshots",
        "transfers",
        "transfer_instructions",
        "transfer_events",
        "ingestion_events",
        "settlement_events",
        "custody_movements",
        "cash_movements",
        "transfer_documents",
        "corporate_actions",
        "exceptions",
        "reconciliation_runs",
        "reconciliation_results",
        "workflow_runs",
        "workflow_attempts",
        "communications",
        "ai_assessments",
        "review_decisions",
        "audit_events",
        "outbox_events",
    }

    require(
        names == expected_entities,
        "Expected logical entity population",
    )

    log = (ROOT / "docs/development_log.md").read_text(encoding="utf-8")

    require(
        "| 0.5 | Financial domain and business rules | Accepted |" in log,
        "Stage 0.5 acceptance recorded",
    )

    require(
        sum(
            log.count(entry)
            for entry in (
                "| 0.6 | System architecture | In progress |",
                "| 0.6 | System architecture | Accepted |",
            )
        )
        == 1,
        "Stage 0.6 status recorded",
    )


def main() -> None:
    """Execute all architecture specification checks."""
    print("=" * 65)
    print("TRANSFEROPS - ARCHITECTURE SPECIFICATION VERIFICATION")
    print("=" * 65)

    rule_ids = get_rule_ids()

    require(len(rule_ids) == 40, "40 business rules available")

    verify_lifecycle(rule_ids)
    verify_workflows(rule_ids)
    verify_documents()

    print()
    print("=" * 65)
    print("ALL ARCHITECTURE SPECIFICATION CONTROLS PASSED")
    print("=" * 65)


if __name__ == "__main__":
    main()
