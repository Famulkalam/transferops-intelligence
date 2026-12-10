"""Independent calendar, corporate action and investigation priority cases."""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from transferops.operations.monitoring import (
    ACTION_TYPES,
    POLICIES,
    Action,
    ClockEvidence,
    Item,
    Leg,
    TransferWindow,
    action_alerts,
    evaluate_deadline,
    local_day,
    rank_items,
    route_policy,
)
from transferops.operations.monitoring_report import (
    build_reports,
    load_actions,
    load_calendar,
    summarise,
    write_reports,
)

ROOT = Path(__file__).resolve().parents[2]
START = datetime(2026, 12, 24, 10, tzinfo=UTC)
OBS = START + timedelta(days=14)


def test_business_calendar() -> None:
    calendar = load_calendar(ROOT / "configs/monitoring_calendar.json")
    assert calendar.add(date(2026, 12, 24), 1, True) == date(2026, 12, 29)
    assert calendar.add(date(2026, 12, 24), 15, True) == date(2027, 1, 19)
    assert calendar.add(date(2027, 3, 25), 1, True) == date(2027, 3, 30)
    with pytest.raises(ValueError, match="Unsupported calendar"):
        calendar.add(date(2027, 12, 31), 1, True)
    with pytest.raises(ValueError, match="Positive deadline"):
        calendar.add(date(2026, 12, 24), 0, False)


def test_london_date() -> None:
    assert local_day(datetime(2026, 7, 1, 23, 30, tzinfo=UTC)) == date(2026, 7, 2)
    with pytest.raises(ValueError, match="Timezone-aware"):
        local_day(datetime(2026, 7, 1))


@pytest.mark.parametrize(
    ("source", "destination", "expected"),
    [
        ("INVEST", "INVEST", "DLP-001"),
        ("STOCKS_ISA", "CASH_ISA", "DLP-002"),
        ("CASH_ISA", "STOCKS_ISA", "DLP-002"),
        ("STOCKS_ISA", "STOCKS_ISA", "DLP-002"),
        ("CASH_ISA", "CASH_ISA", "DLP-003"),
    ],
)
def test_routes(source: str, destination: str, expected: str) -> None:
    assert route_policy(source, destination).policy_id == expected


@pytest.mark.parametrize("key", sorted(POLICIES))
def test_missing_or_invisible_clock(key: str) -> None:
    calendar = load_calendar(ROOT / "configs/monitoring_calendar.json")
    policy = POLICIES[key]
    assert evaluate_deadline(policy, calendar, OBS, None).status == "MISSING_CLOCK_EVIDENCE"
    late = ClockEvidence(policy.clock, START, OBS + timedelta(days=1))
    assert evaluate_deadline(policy, calendar, OBS, late).due is None
    wrong = ClockEvidence("WRONG", START, START)
    assert evaluate_deadline(policy, calendar, OBS, wrong).due is None


@pytest.mark.parametrize(
    ("days", "status"),
    [
        (1, "OPEN"),
        (18, "DUE_SOON"),
        (21, "DUE_TODAY"),
        (22, "OVERDUE"),
    ],
)
def test_deadline_boundaries(days: int, status: str) -> None:
    calendar = load_calendar(ROOT / "configs/monitoring_calendar.json")
    evidence = ClockEvidence("VALIDATED_REQUEST", START, START)
    result = evaluate_deadline(
        POLICIES["DLP-001"], calendar, START + timedelta(days=days), evidence
    )
    assert result.due == date(2027, 1, 14)
    assert result.status == status


def test_completion_evidence() -> None:
    calendar = load_calendar(ROOT / "configs/monitoring_calendar.json")
    policy = POLICIES["DLP-005"]
    evidence = ClockEvidence(policy.clock, START, START)
    assert (
        evaluate_deadline(
            policy, calendar, OBS, evidence, completed=START + timedelta(days=7)
        ).status
        == "COMPLETED_ON_TIME"
    )
    assert (
        evaluate_deadline(
            policy, calendar, OBS, evidence, completed=START + timedelta(days=8)
        ).status
        == "COMPLETED_LATE"
    )
    assert evaluate_deadline(
        policy, calendar, OBS, evidence, completed=OBS + timedelta(days=1)
    ).status == ("INVALID_COMPLETION_EVIDENCE")


def fixture() -> tuple[list[TransferWindow], list[Leg], list[Action], list[Item]]:
    windows = [
        TransferWindow("T1", START, OBS, "INVEST", "INVEST"),
        TransferWindow("T2", START, OBS, "CASH_ISA", "CASH_ISA"),
    ]
    legs = [Leg("I1", "T1", "S1", "MATCHED"), Leg("I2", "T2", None, "MATCHED")]
    event = Action("A1", "S1", "DIVIDEND", START, START + timedelta(days=5), START)
    items = [
        Item("X2", "T2", "I2", "OVER_DELIVERY", "CRITICAL"),
        Item("X1", "T1", "I1", "REVIEW", "REVIEW"),
    ]
    return windows, legs, [event], items


def test_alert_visibility_and_no_entitlement() -> None:
    windows, legs, events, _ = fixture()
    event = events[0]
    events += [
        replace(event, action_id="A2", received=OBS + timedelta(seconds=1)),
        replace(event, action_id="A3", effective=OBS + timedelta(days=7)),
        replace(event, action_id="A4", effective=OBS + timedelta(days=8)),
        replace(event, action_id="A5", instrument_id="S2"),
    ]
    alerts = action_alerts(windows, legs, events)
    assert [(row.action_id, row.timing) for row in alerts] == [
        ("A1", "IN_WINDOW"),
        ("A3", "UPCOMING_7D"),
    ]
    assert alerts[0].financial_outcome == "MATCHED"


def test_invalid_action_and_duplicate() -> None:
    windows, legs, events, _ = fixture()
    with pytest.raises(ValueError, match="Duplicate corporate action"):
        action_alerts(windows, legs, events + events)
    with pytest.raises(ValueError, match="Invalid corporate action"):
        action_alerts(windows, legs, [replace(events[0], kind="UNKNOWN")])
    with pytest.raises(ValueError, match="Orphan instruction"):
        action_alerts(windows, [replace(legs[0], transfer_id="X")], events)


def test_rank_and_conservation() -> None:
    windows, legs, events, items = fixture()
    alerts = action_alerts(windows, legs, events)
    ordered = rank_items(items, windows, alerts)
    assert [row.item.item_id for row in ordered] == ["X2", "X1"]
    assert ordered[1].linked_action_count == 1
    assert ordered == rank_items(list(reversed(items)), list(reversed(windows)), alerts)
    with pytest.raises(ValueError, match="Invalid investigation item"):
        rank_items([replace(items[0], severity="UNKNOWN")], windows, alerts)


def test_reports_and_hashes(tmp_path: Path) -> None:
    windows, legs, events, items = fixture()
    calendar = load_calendar(ROOT / "configs/monitoring_calendar.json")
    reports = build_reports(windows, legs, items, events, calendar)
    summary = summarise(reports)
    assert summary["transfers"] == 2
    assert summary["missing_clock_evidence"] == 2
    assert summary["corporate_action_alerts"] == 1
    assert summary["investigation_items"] == 2
    hashes = write_reports(reports, tmp_path, "development")
    reverse = build_reports(
        list(reversed(windows)), list(reversed(legs)), list(reversed(items)), events, calendar
    )
    assert hashes == write_reports(reverse, tmp_path, "development")


def test_fixture_catalogue() -> None:
    actions = load_actions(ROOT / "configs/synthetic_corporate_actions.csv")
    assert len({row.action_id for row in actions}) == 200
    assert {row.kind for row in actions} == set(ACTION_TYPES)
    for row in actions:
        row.validate()
