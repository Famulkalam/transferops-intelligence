"""Release regressions for fail-closed financial and evidence boundaries."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from sqlalchemy import Connection

from transferops.intelligence.evidence import build_packet, string_list
from transferops.operations import journal, lifecycle, monitoring
from transferops.operations.monitoring_report import load_calendar
from transferops.operations.persistence import digest, schema_for
from transferops.operations.reconciliation import Instruction, Movement, assess, exact

ROOT = Path(__file__).resolve().parents[2]
START = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize("value", [Decimal("NaN"), Decimal("Infinity"), Decimal("1e12")])
def test_reject_nonfinite_or_excess_amount(value: Decimal) -> None:
    assert not exact(value, True)
    assert not exact(value, False)


@pytest.mark.parametrize("case", ["naive", "before_request", "ingestion_before_effective", "zero"])
def test_invalid_delivery_cannot_clear(case: str) -> None:
    instruction = Instruction(
        "I",
        "A",
        "INBOUND",
        "SYN",
        None,
        "CP",
        Decimal(100),
        START,
        START + timedelta(days=5),
        START + timedelta(days=7),
    )
    event = Movement(
        "E",
        "settlement_events",
        "CP",
        "E",
        "I",
        "A",
        "INBOUND",
        "SYN",
        None,
        Decimal(100),
        START + timedelta(days=1),
        START + timedelta(days=2),
    )
    internal = replace(
        event,
        delivery_id="I",
        stream="custody_movements",
        source_system="CUSTODY_MOVEMENTS",
    )
    if case == "naive":
        event = replace(event, effective_at=START.replace(tzinfo=None))
    elif case == "before_request":
        event = replace(event, effective_at=START - timedelta(seconds=1))
    elif case == "ingestion_before_effective":
        event = replace(event, ingested_at=START)
    else:
        event = replace(event, value=Decimal(0))
    result = assess(instruction, [event, internal])
    assert result.outcome == "IDENTITY_MISMATCH"
    assert result.external == 0 and result.internal == 100
    assert not result.financial_match
    assert result.issues == (
        "UNSUPPORTED_MOVEMENT_SIGN" if case == "zero" else "INVALID_TIMESTAMP",
    )


def test_unsupported_observation_window() -> None:
    instruction = Instruction(
        "I",
        "A",
        "INBOUND",
        "SYN",
        None,
        "CP",
        Decimal(100),
        START,
        START + timedelta(days=5),
        START + timedelta(days=7),
    )
    with pytest.raises(ValueError, match="Cutoff outside"):
        assess(instruction, [], effective_cutoff=START - timedelta(seconds=1))


def test_unsupported_and_ambiguous_routes(tmp_path: Path) -> None:
    route = lifecycle.Route("INVEST", "INVEST", "INBOUND", "IN_SPECIE", "PARTIAL")
    path = ROOT / "configs/transfer_eligibility.csv"
    with pytest.raises(ValueError, match="Unsupported route"):
        lifecycle.route_policy(path, replace(route, source="UNKNOWN"))
    broken = tmp_path / "policy.csv"
    text = path.read_text()
    broken.write_text(text + "\n".join(text.splitlines()[1:]) + "\n")
    with pytest.raises(ValueError, match="Missing or ambiguous policy"):
        lifecycle.route_policy(broken, route)


@pytest.mark.parametrize("source,destination", [("UNKNOWN", "INVEST"), ("INVEST", "CASH_ISA")])
def test_incompatible_monitoring_routes(source: str, destination: str) -> None:
    with pytest.raises(ValueError, match="account route"):
        monitoring.route_policy(source, destination)


def test_out_of_calendar_cannot_invent_due_date() -> None:
    calendar = load_calendar(ROOT / "configs/monitoring_calendar.json")
    start = datetime(2027, 12, 30, tzinfo=UTC)
    evidence = monitoring.ClockEvidence("VALIDATED_REQUEST", start, start)
    result = monitoring.evaluate_deadline(monitoring.POLICIES["DLP-001"], calendar, start, evidence)
    assert result.status == "CALENDAR_REVIEW" and result.due is None


def test_invalid_monitoring_identity() -> None:
    window = monitoring.TransferWindow("T", START, START + timedelta(days=1), "INVEST", "INVEST")
    with pytest.raises(ValueError, match="Invalid transfer observation"):
        _ = replace(window, observed=START - timedelta(seconds=1)).age
    leg = monitoring.Leg("I", "T", "SYN", "MATCHED")
    with pytest.raises(ValueError, match="Duplicate transfer"):
        monitoring.action_alerts([window, window], [leg], [])
    with pytest.raises(ValueError, match="Duplicate instruction"):
        monitoring.action_alerts([window], [leg, leg], [])
    with pytest.raises(ValueError, match="Duplicate monitoring identity"):
        monitoring.rank_items([], [window, window], [])
    alert = monitoring.Alert("A", "I", "OTHER", "SYN", "DIVIDEND", "IN_WINDOW", "MATCHED")
    with pytest.raises(ValueError, match="Orphan alert"):
        monitoring.rank_items([], [window], [alert])


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"kind": 1, "evidence": None, "document_id": None},
        {"kind": "DELIVERY", "evidence": [], "document_id": None},
    ],
)
def test_journal_command_rejects_malformed_input(data: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        journal.parse_command(data)


@pytest.mark.parametrize("case", ["definition", "sequence", "result"])
def test_journal_detects_history_corruption(case: str) -> None:
    case_id = "RELEASE-TEST"
    definition = journal.definition(case_id, "SECURITY", ROOT)
    conn = MagicMock(spec=Connection)
    stored = MagicMock()
    stored.one.return_value = (
        "SECURITY",
        "incorrect" if case == "definition" else digest(definition),
        definition,
    )
    command = journal.Command("DOCUMENT", document_id=f"{case_id}-DOC")
    history: list[tuple[int, dict[str, object], dict[str, object]]]
    history = [(2 if case == "sequence" else 1, journal.command_data(command), {})]
    conn.execute.side_effect = [stored, history]
    with pytest.raises(
        ValueError,
        match={
            "definition": "definition changed",
            "sequence": "sequence gap",
            "result": "result mismatch",
        }[case],
    ):
        journal.read_history(conn, case_id, ROOT)
    assert all("SELECT" in str(call.args[0]) for call in conn.execute.call_args_list)


def test_invalid_command_identity_never_queries_database() -> None:
    conn = MagicMock(spec=Connection)
    with pytest.raises(ValueError, match="Invalid command identity"):
        journal.append(conn, "T", "", journal.Command("DOCUMENT"), ROOT)
    conn.execute.assert_not_called()


@pytest.mark.parametrize("value", [None, "E1", ["E1", "E1"], [1], [""]])
def test_malformed_evidence_references(value: object) -> None:
    with pytest.raises(ValueError, match="evidence"):
        string_list(value)


def test_reserved_scope_rejected_before_evidence_processing() -> None:
    with pytest.raises(ValueError, match="Unsupported operational split"):
        build_packet("locked", {})
    with pytest.raises(ValueError, match="Unsupported operational split"):
        schema_for("locked")
