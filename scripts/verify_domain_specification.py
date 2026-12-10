"""Verify the structural integrity of the financial specification."""

import csv
import itertools
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ACCOUNTS = ("INVEST", "STOCKS_ISA", "CASH_ISA")
DIRECTIONS = ("INBOUND", "OUTBOUND")
METHODS = ("IN_SPECIE", "CASH", "MIXED")
EXTENTS = ("FULL", "PARTIAL")

Case = tuple[str, str, str, str, str]

ELIGIBILITY_FIELDS = (
    "policy_id",
    "source_account",
    "destination_account",
    "direction",
    "transfer_method",
    "extent",
    "decision",
    "cash_currency",
    "rule_ids",
)

DEADLINE_FIELDS = (
    "policy_id",
    "scope",
    "days",
    "day_type",
    "clock_start",
    "classification",
    "rule_id",
)


def require(condition: bool, message: str) -> None:
    """Fail explicitly when a specification control is violated."""
    if not condition:
        raise RuntimeError(f"[FAIL] {message}")

    print(f"[PASS] {message}")


def read_document(relative_path: str) -> str:
    """Read a required non-empty document."""
    path = ROOT / relative_path

    require(
        path.is_file(),
        f"Document exists: {relative_path}",
    )

    text = path.read_text(encoding="utf-8")

    require(
        bool(text.strip()),
        f"Document populated: {relative_path}",
    )

    return text


def verify_numbered_identifiers(
    text: str,
    prefix: str,
    count: int,
) -> set[str]:
    """Verify unique and sequential document identifiers."""
    identifiers = re.findall(
        rf"^### ({prefix}-\d{{3}})\s",
        text,
        flags=re.MULTILINE,
    )

    expected = [f"{prefix}-{number:03d}" for number in range(1, count + 1)]

    require(
        identifiers == expected,
        f"{count} unique sequential {prefix} identifiers",
    )

    return set(identifiers)


def verify_stage_four() -> None:
    """Verify the previously established project specification."""
    print()
    print("===== PROJECT CHARTER AND MEASUREMENT CONTROLS =====")

    charter = read_document("docs/project_charter.md")
    metrics = read_document("docs/measurement_framework.md")
    releases = read_document("docs/release_plan.md")

    verify_numbered_identifiers(charter, "OBJ", 10)
    verify_numbered_identifiers(metrics, "MET", 26)

    required_sections = (
        "## 7. Functional scope",
        "## 8. Explicit exclusions",
        "## 9. Data strategy",
        "## 11. AI authority boundary",
        "## 14. Evaluation strategy",
        "## 17. Change control",
        "## 18. Project limitations",
        "## 20. Stage 0.5 financial scope clarification",
    )

    for section in required_sections:
        if charter.count(section) != 1:
            raise RuntimeError(f"Missing or duplicated charter section: {section}")

    require(
        True,
        "Required project charter sections exist exactly once",
    )

    versions = re.findall(
        r"^## Release (v\d+\.\d+)\s",
        releases,
        flags=re.MULTILINE,
    )

    require(
        versions == ["v0.1", "v0.2", "v0.3", "v0.9", "v1.0"],
        "Five expected release identifiers",
    )

    require(
        charter.count("## 20. Stage 0.5 financial scope clarification") == 1,
        "No duplicate financial scope clarification",
    )


def verify_sources_and_rules() -> set[str]:
    """Check the source and business rule register."""
    print()
    print("===== FINANCIAL SOURCE AND BUSINESS RULE CONTROLS =====")

    sources = read_document("docs/source_register.md")
    rules = read_document("docs/business_rules.md")

    source_ids = verify_numbered_identifiers(
        sources,
        "SRC",
        19,
    )

    rule_ids = verify_numbered_identifiers(
        rules,
        "BR",
        40,
    )

    blocks = re.split(
        r"^### BR-\d{3}\s",
        rules,
        flags=re.MULTILINE,
    )[1:]

    require(
        len(blocks) == 40,
        "Forty identifiable business rule sections",
    )

    classifications = {
        "GUIDANCE",
        "BROKER",
        "STANDARD",
        "INTERNAL",
    }

    for index, block in enumerate(blocks, start=1):
        rule_id = f"BR-{index:03d}"

        classification = re.search(
            r"^Classification: (\w+)$",
            block,
            flags=re.MULTILINE,
        )

        if classification is None:
            raise RuntimeError(f"Missing classification: {rule_id}")

        if classification.group(1) not in classifications:
            raise RuntimeError(f"Invalid classification: {rule_id}")

        source_line = re.search(
            r"^Sources: (.+)$",
            block,
            flags=re.MULTILINE,
        )

        if source_line is None:
            raise RuntimeError(f"Missing source references: {rule_id}")

        references = re.findall(
            r"SRC-\d{3}",
            source_line.group(1),
        )

        if not references or not set(references) <= source_ids:
            raise RuntimeError(f"Unknown source reference: {rule_id}")

        if len(references) != len(set(references)):
            raise RuntimeError(f"Duplicated source reference: {rule_id}")

        if "Implementation:" not in block:
            raise RuntimeError(f"Missing implementation requirement: {rule_id}")

    require(
        True,
        "All 40 business rules have valid source references",
    )

    require(
        True,
        "All 40 business rules have valid classifications",
    )

    require(
        True,
        "All 40 business rules specify implementation requirements",
    )

    return rule_ids


def read_csv(
    relative_path: str,
    expected_fields: tuple[str, ...],
) -> list[dict[str, str]]:
    """Read and validate a structured policy configuration."""
    path = ROOT / relative_path

    require(
        path.is_file(),
        f"Configuration exists: {relative_path}",
    )

    with path.open(
        encoding="utf-8",
        newline="",
    ) as file:
        reader = csv.DictReader(file)

        require(
            tuple(reader.fieldnames or ()) == expected_fields,
            f"Correct CSV schema: {relative_path}",
        )

        rows = list(reader)

    require(
        bool(rows),
        f"Configuration populated: {relative_path}",
    )

    for index, row in enumerate(rows, start=2):
        if set(row) != set(expected_fields):
            raise RuntimeError(f"Unexpected CSV fields: {relative_path}, row {index}")

        for field in expected_fields:
            if not row.get(field):
                raise RuntimeError(f"Missing value: {relative_path}, row {index}, field {field}")

            if row[field] != row[field].strip():
                raise RuntimeError(
                    f"Unexpected whitespace: {relative_path}, row {index}, field {field}"
                )

    return rows


def policy_matches(
    row: dict[str, str],
    case: Case,
) -> bool:
    """Evaluate a policy row against an eligibility combination."""
    fields = (
        "source_account",
        "destination_account",
        "direction",
        "transfer_method",
        "extent",
    )

    return all(
        row[field] in (value, "ANY")
        for field, value in zip(
            fields,
            case,
            strict=True,
        )
    )


def expected_decision(case: Case) -> str:
    """Independent eligibility specification oracle."""
    source, destination, direction, method, extent = case

    if "INVEST" in (source, destination):
        return "ALLOW" if source == destination == "INVEST" and method == "IN_SPECIE" else "REJECT"

    if "CASH_ISA" in (source, destination):
        return "ALLOW" if method == "CASH" else "REJECT"

    if method == "CASH":
        return "ALLOW"

    if direction == "OUTBOUND" and extent == "PARTIAL":
        return "REJECT"

    return "ALLOW"


def verify_policy_values(
    rows: list[dict[str, str]],
    rule_ids: set[str],
) -> None:
    """Validate permitted values in eligibility configuration."""
    valid_values = {
        "source_account": set(ACCOUNTS),
        "destination_account": set(ACCOUNTS),
        "direction": {*DIRECTIONS, "ANY"},
        "transfer_method": {*METHODS, "ANY"},
        "extent": {*EXTENTS, "ANY"},
        "decision": {"ALLOW", "REJECT"},
        "cash_currency": {"GBP", "NA"},
    }

    for row in rows:
        policy_id = row["policy_id"]

        for field, permitted in valid_values.items():
            if row[field] not in permitted:
                raise RuntimeError(f"Invalid policy value: {policy_id}, {field}={row[field]}")

        references = row["rule_ids"].split(";")

        if not references or not set(references) <= rule_ids:
            raise RuntimeError(f"Unknown business rule reference: {policy_id}")

        if len(references) != len(set(references)):
            raise RuntimeError(f"Duplicate business rule reference: {policy_id}")

    require(
        True,
        "All eligibility policy values are valid",
    )

    require(
        True,
        "All eligibility policy rule references are valid",
    )


def verify_eligibility(rule_ids: set[str]) -> None:
    """Verify complete and unambiguous eligibility coverage."""
    print()
    print("===== TRANSFER ELIGIBILITY CONTROLS =====")

    rows = read_csv(
        "configs/transfer_eligibility.csv",
        ELIGIBILITY_FIELDS,
    )

    expected_ids = [f"ELG-{number:03d}" for number in range(1, 25)]

    require(
        [row["policy_id"] for row in rows] == expected_ids,
        "Twenty-four unique eligibility policies",
    )

    verify_policy_values(rows, rule_ids)

    checked = 0
    allowed = 0
    rejected = 0

    account_summary: dict[
        tuple[str, str],
        dict[str, int],
    ] = {}

    policy_usage = {row["policy_id"]: 0 for row in rows}

    combinations = itertools.product(
        ACCOUNTS,
        ACCOUNTS,
        DIRECTIONS,
        METHODS,
        EXTENTS,
    )

    for case in combinations:
        matches = [row for row in rows if policy_matches(row, case)]

        if len(matches) != 1:
            raise RuntimeError(
                f"Missing or overlapping eligibility policy: {case}; matches={len(matches)}"
            )

        row = matches[0]

        policy_usage[row["policy_id"]] += 1

        expected = expected_decision(case)

        if row["decision"] != expected:
            raise RuntimeError(
                f"Eligibility disagreement: {case}; expected={expected}, observed={row['decision']}"
            )

        pair = (case[0], case[1])

        if pair not in account_summary:
            account_summary[pair] = {
                "ALLOW": 0,
                "REJECT": 0,
            }

        account_summary[pair][expected] += 1

        if expected == "ALLOW":
            allowed += 1

            expected_currency = "GBP" if case[3] in {"CASH", "MIXED"} else "NA"
        else:
            rejected += 1
            expected_currency = "NA"

        if row["cash_currency"] != expected_currency:
            raise RuntimeError(f"Incorrect cash currency policy: {case}")

        checked += 1

    require(
        checked == 108,
        "All 108 supported-scope combinations checked",
    )

    require(
        allowed == 26,
        "Expected 26 conditionally eligible combinations",
    )

    require(
        rejected == 82,
        "Expected 82 rejected combinations",
    )

    require(
        allowed + rejected == checked,
        "Eligibility population conservation",
    )

    require(
        all(count > 0 for count in policy_usage.values()),
        "All 24 eligibility policies are reachable",
    )

    expected_allowed_by_pair = {
        ("INVEST", "INVEST"): 4,
        ("INVEST", "STOCKS_ISA"): 0,
        ("INVEST", "CASH_ISA"): 0,
        ("STOCKS_ISA", "INVEST"): 0,
        ("STOCKS_ISA", "STOCKS_ISA"): 10,
        ("STOCKS_ISA", "CASH_ISA"): 4,
        ("CASH_ISA", "INVEST"): 0,
        ("CASH_ISA", "STOCKS_ISA"): 4,
        ("CASH_ISA", "CASH_ISA"): 4,
    }

    for pair, expected_count in expected_allowed_by_pair.items():
        observed = account_summary[pair]["ALLOW"]

        if observed != expected_count:
            raise RuntimeError(f"Account route mismatch: {pair}")

        if sum(account_summary[pair].values()) != 12:
            raise RuntimeError(f"Account route population mismatch: {pair}")

    require(
        True,
        "Independent account-route totals verified",
    )

    print()
    print("ACCOUNT ROUTE SUMMARY")
    print("-" * 65)

    for pair, counts in account_summary.items():
        print(
            f"{pair[0]:12} -> {pair[1]:12} | "
            f"Allowed: {counts['ALLOW']:2} | "
            f"Rejected: {counts['REJECT']:2}"
        )

    print("-" * 65)
    print(f"Total combinations: {checked}")
    print(f"Conditionally eligible: {allowed}")
    print(f"Rejected: {rejected}")
    print(f"Eligible share: {allowed / checked:.2%}")
    print(f"Rejected share: {rejected / checked:.2%}")


def verify_deadlines(rule_ids: set[str]) -> None:
    """Verify deadline policy definitions and monitoring clocks."""
    print()
    print("===== DEADLINE POLICY CONTROLS =====")

    rows = read_csv(
        "configs/deadline_policies.csv",
        DEADLINE_FIELDS,
    )

    expected = {
        "DLP-001": (
            "INVEST_TRANSFER",
            21,
            "CALENDAR",
            "VALIDATED_REQUEST_RECEIVED",
            "BROKER_SERVICE_TARGET",
            "BR-029",
        ),
        "DLP-002": (
            "OTHER_ISA_TRANSFER",
            30,
            "CALENDAR",
            "VALIDATED_REQUEST_RECEIVED",
            "GUIDANCE_BASED_TARGET",
            "BR-030",
        ),
        "DLP-003": (
            "CASH_ISA_TO_CASH_ISA",
            15,
            "BUSINESS",
            "RECEIVING_MANAGER_INSTRUCTION_OR_VALID_LATER_DATE",
            "GUIDANCE_TIMETABLE",
            "BR-031",
        ),
        "DLP-004": (
            "APPLICABLE_NON_CASH_ISA_HISTORY",
            30,
            "CALENDAR",
            "TRANSFER_EFFECTIVE_DATE",
            "GUIDANCE_TIMETABLE",
            "BR-033",
        ),
        "DLP-005": (
            "APPLICABLE_INBOUND_RESIDUAL_CASH",
            7,
            "CALENDAR",
            "AWAITING_CASH_STATUS_ENTERED",
            "BROKER_STATUS_REFERENCE",
            "BR-034",
        ),
    }

    require(
        len(rows) == 5,
        "Five deadline policies",
    )

    observed: dict[
        str,
        tuple[str, int, str, str, str, str],
    ] = {}

    for row in rows:
        policy_id = row["policy_id"]

        if policy_id in observed:
            raise RuntimeError(f"Duplicate deadline policy: {policy_id}")

        if row["rule_id"] not in rule_ids:
            raise RuntimeError(f"Unknown deadline rule: {policy_id}")

        days = int(row["days"])

        if days <= 0:
            raise RuntimeError(f"Invalid deadline duration: {policy_id}")

        observed[policy_id] = (
            row["scope"],
            days,
            row["day_type"],
            row["clock_start"],
            row["classification"],
            row["rule_id"],
        )

    require(
        observed == expected,
        "Deadline scopes, durations, clocks and classifications verified",
    )

    require(
        len({row["scope"] for row in rows}) == 5,
        "Unique deadline policy scopes",
    )

    require(
        observed["DLP-005"][4] == "BROKER_STATUS_REFERENCE",
        "Residual cash status is not a financial closure deadline",
    )

    print()
    print("DEADLINE SUMMARY")
    print("-" * 65)

    for policy_id, values in observed.items():
        print(f"{policy_id}: {values[0]} | {values[1]} {values[2]} days")


def verify_domain_model() -> None:
    """Check the presence of key financial domain definitions."""
    print()
    print("===== FINANCIAL DOMAIN MODEL CONTROLS =====")

    domain = read_document("docs/domain_model.md")

    required_sections = (
        "## 1. Core operational entities",
        "## 2. Transfer direction",
        "## 3. Transfer methods",
        "## 4. Transfer extent",
        "## 6. Financial measurement units",
        "## 7. Financial direction convention",
        "## 8. Temporal attributes",
        "## 9. Three-way reconciliation model",
        "## 10. Closure dimensions",
        "## 11. Corporate action context",
        "## 12. Financial control limitations",
    )

    for section in required_sections:
        if domain.count(section) != 1:
            raise RuntimeError(f"Missing or duplicated domain section: {section}")

    require(
        True,
        "Required financial domain sections established",
    )

    expected_residuals = (
        "External residual = expected - externally confirmed.",
        "Internal residual = expected - internally booked.",
        "Cross-record residual = externally confirmed - internally booked.",
    )

    for residual in expected_residuals:
        if domain.count(residual) != 1:
            raise RuntimeError(f"Missing reconciliation definition: {residual}")

    require(
        True,
        "All three financial residual definitions established",
    )

    required_closure_dimensions = (
        "Customer-facing completion:",
        "Securities reconciliation:",
        "Cash reconciliation:",
        "Documentation completion:",
        "Financial control closure:",
        "Administrative closure:",
    )

    require(
        all(dimension in domain for dimension in required_closure_dimensions),
        "Independent closure dimensions documented",
    )


def verify_development_log() -> None:
    """Verify the current development stage register."""
    print()
    print("===== DEVELOPMENT GOVERNANCE CONTROLS =====")

    log = read_document("docs/development_log.md")

    require(
        log.count("| 0.4 | Project charter and scope | Accepted |") == 1,
        "Stage 0.4 acceptance recorded",
    )

    valid_stage_five_entries = (
        "| 0.5 | Financial domain and business rules | In progress |",
        "| 0.5 | Financial domain and business rules | Accepted |",
    )

    require(
        sum(log.count(entry) for entry in valid_stage_five_entries) == 1,
        "Stage 0.5 development status correctly recorded",
    )

    require(
        log.count("## Stage 0.5 - Financial domain and business rules") == 1,
        "Unique Stage 0.5 development section",
    )


def main() -> None:
    """Execute all financial specification controls."""
    print("=" * 65)
    print("TRANSFEROPS - FINANCIAL SPECIFICATION VERIFICATION")
    print("=" * 65)

    verify_stage_four()

    rule_ids = verify_sources_and_rules()

    verify_eligibility(rule_ids)
    verify_deadlines(rule_ids)
    verify_domain_model()
    verify_development_log()

    print()
    print("=" * 65)
    print("ALL FINANCIAL SPECIFICATION CONTROLS PASSED")
    print("=" * 65)


if __name__ == "__main__":
    main()
